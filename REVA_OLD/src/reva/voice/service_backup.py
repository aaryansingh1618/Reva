"""Voice Service — orchestrates the full voice pipeline."""

from __future__ import annotations

import base64
import logging
from collections import deque

import numpy as np

from reva.brain.service import BrainService
from reva.config import settings
from reva.voice.stt import SpeechToText
from reva.voice.tts import TextToSpeech
from reva.voice.vad import VoiceActivityDetector

logger = logging.getLogger(__name__)

# Pre-roll buffer size: ~288ms at 16kHz with 512-sample chunks → 9 chunks
_PREROLL_CHUNKS = 9


class VoiceService:
    """
    Orchestrates the complete voice pipeline:

    Microphone → VAD → STT → Brain → TTS → Speaker

    Each component is lazily initialized and gracefully degrades
    if not available (e.g., no Piper installed = text-only mode).
    """

    def __init__(self, brain_service: BrainService) -> None:
        self._brain = brain_service
        self._vad = VoiceActivityDetector(
            threshold=settings.vad_threshold,
            silence_duration_ms=settings.silence_duration_ms,
        )
        self._stt = SpeechToText()
        self._tts = TextToSpeech()
        self._initialized = False

    def initialize(self) -> None:
        """Initialize all voice components."""
        if self._initialized:
            return

        logger.info("Initializing Voice Engine...")
        self._vad.initialize()
        self._stt.initialize()
        self._tts.initialize()
        self._initialized = True

        status = []
        if self._stt.is_ready:
            status.append("STT ✓")
        else:
            status.append("STT ✗")
        if self._tts.is_ready:
            status.append("TTS ✓")
        else:
            status.append("TTS ✗")
        status.append("VAD ✓")

        logger.info(f"Voice Engine ready: {', '.join(status)}")

    async def transcribe(self, audio_data: bytes) -> str:
        """
        Transcribe audio bytes to text.

        Args:
            audio_data: WAV audio file bytes

        Returns:
            Transcribed text
        """
        if not self._initialized:
            self.initialize()

        if not self._stt.is_ready:
            raise RuntimeError("Speech-to-text is not available")

        return self._stt.transcribe(audio_data)

    async def synthesize(self, text: str) -> bytes | None:
        """
        Convert text to speech audio.

        Args:
            text: Text to speak

        Returns:
            WAV audio bytes, or None if TTS unavailable
        """
        if not self._initialized:
            self.initialize()

        return self._tts.synthesize(text)

    async def voice_chat(self, audio_data: bytes) -> dict:
        """
        Complete voice conversation turn:
        1. Transcribe speech to text
        2. Send to Brain for response
        3. Synthesize response to speech

        Returns dict with text and optional audio.
        """
        if not self._initialized:
            self.initialize()

        # 1. Transcribe
        user_text = self._stt.transcribe(audio_data)
        if not user_text:
            return {"user_text": "", "response_text": "", "audio": None}

        # 2. Get Brain response
        response = await self._brain.chat(user_text)

        # 3. Synthesize response
        response_audio = self._tts.synthesize(response.response) if self._tts.is_ready else None

        return {
            "user_text": user_text,
            "response_text": response.response,
            "audio": base64.b64encode(response_audio).decode() if response_audio else None,
            "personality_mode": response.personality_mode,
        }

    def process_audio_chunk(self, audio_chunk: np.ndarray) -> dict:
        """Process a small audio chunk through VAD."""
        if not self._initialized:
            self.initialize()
        return self._vad.process_chunk(audio_chunk)

    def listen_for_speech(
        self,
        max_duration_sec: float = 12.0,
        sample_rate: int = 16000,
    ) -> np.ndarray | None:
        """
        Listen to microphone using Silero VAD until user finishes speaking.

        Maintains a rolling pre-roll buffer (~288ms) so the beginning of
        words is not lost.  Speech must be confirmed by the VAD state
        machine (multiple consecutive speech chunks) before recording
        starts.  If speech is never confirmed, returns None — no audio
        is sent to Whisper.

        Returns:
            16kHz float32 numpy array, or None if no confirmed speech.
        """
        try:
            import sounddevice as sd
        except Exception as e:
            logger.error(f"sounddevice unavailable: {e}")
            return None

        if not self._initialized:
            self.initialize()

        self._vad.reset()
        chunk_samples = 512  # ~32ms at 16kHz

        # Rolling pre-roll buffer: keeps recent chunks so we can prepend
        # them once speech is confirmed.
        preroll: deque[np.ndarray] = deque(maxlen=_PREROLL_CHUNKS)

        audio_buffer: list[np.ndarray] = []
        speech_confirmed = False
        silence_after_speech_ms = 0

        try:
            with sd.InputStream(samplerate=sample_rate, channels=1, dtype="float32") as stream:
                max_chunks = int(max_duration_sec * sample_rate / chunk_samples)
                for _ in range(max_chunks):
                    chunk, _ = stream.read(chunk_samples)
                    chunk_flat = chunk.flatten()
                    vad_res = self._vad.process_chunk(chunk_flat)

                    if not speech_confirmed:
                        # Keep filling pre-roll until speech is confirmed
                        preroll.append(chunk_flat)
                        if vad_res.get("speech_started"):
                            speech_confirmed = True
                            # Prepend the pre-roll buffer
                            audio_buffer.extend(preroll)
                            preroll.clear()
                    else:
                        # Speech is confirmed — record everything
                        audio_buffer.append(chunk_flat)

                        if vad_res.get("is_speech"):
                            silence_after_speech_ms = 0
                        else:
                            silence_after_speech_ms += chunk_samples * 1000 // sample_rate
                            if silence_after_speech_ms >= settings.silence_duration_ms:
                                break
        except Exception as e:
            logger.error(f"Microphone recording error: {e}")
            return None

        if speech_confirmed and audio_buffer:
            return np.concatenate(audio_buffer)

        # Speech was never confirmed — do NOT send noise to Whisper.
        return None

    @property
    def is_ready(self) -> bool:
        return self._initialized and self._stt.is_ready
