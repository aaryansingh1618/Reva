"""Voice Service — orchestrates the complete Reva voice pipeline."""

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

# 9 × 32 ms ≈ 288 ms.
# Keeps the beginning of speech from being lost while VAD confirms speech.
_PREROLL_CHUNKS = 9


class VoiceService:
    """
    Complete voice pipeline:

        Microphone
            ↓
        VAD
            ↓
        Speech confirmation
            ↓
        Pre-roll
            ↓
        Audio preprocessing
            ↓
        Whisper STT
            ↓
        Brain
            ↓
        TTS
            ↓
        Speaker

    The service is designed to fail safely:
    microphone/VAD/STT/TTS failures should not crash Reva.
    """

    def __init__(self, brain_service: BrainService) -> None:
        self._brain = brain_service

        self._vad = VoiceActivityDetector(
            threshold=settings.vad_threshold,
            silence_duration_ms=settings.silence_duration_ms,
            start_confirmation_chunks=3,
        )

        self._stt = SpeechToText()
        self._tts = TextToSpeech()

        self._initialized = False

    # ------------------------------------------------------------------
    # INITIALIZATION
    # ------------------------------------------------------------------

    def initialize(self) -> None:
        """Initialize VAD, STT and TTS."""
        if self._initialized:
            return

        logger.info("Initializing Voice Engine...")

        try:
            self._vad.initialize()
        except Exception:
            logger.exception("VAD initialization failed")

        try:
            self._stt.initialize()
        except Exception:
            logger.exception("STT initialization failed")

        try:
            self._tts.initialize()
        except Exception:
            logger.exception("TTS initialization failed")

        self._initialized = True

        status = [
            "STT ✓" if self._stt.is_ready else "STT ✗",
            "TTS ✓" if self._tts.is_ready else "TTS ✗",
            "VAD ✓",
        ]

        logger.info(
            "Voice Engine ready: %s",
            ", ".join(status),
        )

    # ------------------------------------------------------------------
    # AUDIO SANITIZATION
    # ------------------------------------------------------------------

    @staticmethod
    def _sanitize_audio(audio: np.ndarray) -> np.ndarray:
        """
        Basic safety sanitization for microphone chunks.

        Does not perform aggressive normalization because VAD should
        receive an approximately natural microphone signal.
        """

        if audio is None:
            return np.array([], dtype=np.float32)

        try:
            audio = np.asarray(
                audio,
                dtype=np.float32,
            ).reshape(-1)
        except Exception:
            return np.array([], dtype=np.float32)

        if audio.size == 0:
            return audio

        audio = np.nan_to_num(
            audio,
            nan=0.0,
            posinf=0.0,
            neginf=0.0,
        )

        audio = np.clip(
            audio,
            -1.0,
            1.0,
        )

        return audio.astype(
            np.float32,
            copy=False,
        )

    @staticmethod
    def _preprocess_audio(audio: np.ndarray) -> np.ndarray:
        """
        Clean confirmed speech before sending it to Whisper.

        Operations:
        - convert to mono float32
        - remove invalid samples
        - remove DC offset
        - prevent clipping
        - gently normalize unusually quiet recordings
        - preserve normal speech dynamics
        """

        if audio is None:
            return np.array([], dtype=np.float32)

        try:
            audio = np.asarray(
                audio,
                dtype=np.float32,
            ).reshape(-1)
        except Exception:
            return np.array([], dtype=np.float32)

        if audio.size == 0:
            return audio

        # Remove NaN / Infinity.
        audio = np.nan_to_num(
            audio,
            nan=0.0,
            posinf=0.0,
            neginf=0.0,
        )

        # Remove DC offset.
        audio = audio - np.mean(audio)

        # Keep signal in valid float audio range.
        audio = np.clip(
            audio,
            -1.0,
            1.0,
        )

        # Only boost genuinely quiet recordings.
        # Do NOT normalize loud speech aggressively.
        peak = float(
            np.max(
                np.abs(audio)
            )
        )

        if 0.01 < peak < 0.35:
            audio = (
                audio
                / peak
                * 0.75
            )

        # Final safety clamp.
        audio = np.clip(
            audio,
            -1.0,
            1.0,
        )

        return audio.astype(
            np.float32,
            copy=False,
        )

    # ------------------------------------------------------------------
    # STT
    # ------------------------------------------------------------------

    async def transcribe(
        self,
        audio_data: bytes,
    ) -> str:
        """Transcribe WAV audio bytes into text."""

        if not self._initialized:
            self.initialize()

        if not self._stt.is_ready:
            raise RuntimeError(
                "Speech-to-text is not available"
            )

        if not audio_data:
            return ""

        try:
            return self._stt.transcribe(
                audio_data
            )
        except Exception:
            logger.exception(
                "STT transcription failed"
            )
            return ""

    # ------------------------------------------------------------------
    # TTS
    # ------------------------------------------------------------------

    async def synthesize(
        self,
        text: str,
    ) -> bytes | None:
        """Convert text to speech."""

        if not self._initialized:
            self.initialize()

        if not text:
            return None

        if not self._tts.is_ready:
            return None

        try:
            return self._tts.synthesize(
                text
            )
        except Exception:
            logger.exception(
                "TTS synthesis failed"
            )
            return None

    # ------------------------------------------------------------------
    # COMPLETE VOICE CHAT
    # ------------------------------------------------------------------

    async def voice_chat(
        self,
        audio_data: bytes,
    ) -> dict:
        """
        Run one complete voice conversation:

            audio → STT → Brain → TTS
        """

        if not self._initialized:
            self.initialize()

        user_text = ""

        try:
            if audio_data:
                user_text = self._stt.transcribe(
                    audio_data
                )
        except Exception:
            logger.exception(
                "Voice-chat STT failed"
            )

        if not user_text:
            return {
                "user_text": "",
                "response_text": "",
                "audio": None,
                "personality_mode": None,
            }

        try:
            response = await self._brain.chat(
                user_text
            )
        except Exception:
            logger.exception(
                "Brain voice-chat request failed"
            )

            return {
                "user_text": user_text,
                "response_text": "",
                "audio": None,
                "personality_mode": None,
            }

        response_audio = None

        if self._tts.is_ready:
            try:
                response_audio = self._tts.synthesize(
                    response.response
                )
            except Exception:
                logger.exception(
                    "TTS synthesis failed"
                )

        encoded_audio = None

        if response_audio:
            try:
                encoded_audio = base64.b64encode(
                    response_audio
                ).decode()
            except Exception:
                logger.exception(
                    "Could not encode TTS audio"
                )

        return {
            "user_text": user_text,
            "response_text": response.response,
            "audio": encoded_audio,
            "personality_mode": response.personality_mode,
        }

    # ------------------------------------------------------------------
    # VAD CHUNK PROCESSING
    # ------------------------------------------------------------------

    def process_audio_chunk(
        self,
        audio_chunk: np.ndarray,
    ) -> dict:
        """Process one microphone chunk through VAD."""

        if not self._initialized:
            self.initialize()

        audio_chunk = self._sanitize_audio(
            audio_chunk
        )

        if audio_chunk.size == 0:
            return {
                "is_speech": False,
                "speech_started": False,
                "speech_ended": False,
            }

        try:
            return self._vad.process_chunk(
                audio_chunk
            )
        except Exception:
            logger.exception(
                "VAD chunk processing failed"
            )

            return {
                "is_speech": False,
                "speech_started": False,
                "speech_ended": False,
            }

    # ------------------------------------------------------------------
    # MICROPHONE LISTENING
    # ------------------------------------------------------------------

    def listen_for_speech(
        self,
        max_duration_sec: float = 12.0,
        sample_rate: int = 16000,
    ) -> np.ndarray | None:
        """
        Listen until a confirmed utterance finishes.

        Features:
        - 16 kHz mono float32 capture
        - VAD speech confirmation
        - ~288 ms pre-roll
        - silence-based utterance ending
        - audio preprocessing
        - safe failure handling

        Returns:
            Clean float32 audio at 16 kHz,
            or None when no speech is confirmed.
        """

        try:
            import sounddevice as sd
        except Exception as exc:
            logger.error(
                "sounddevice unavailable: %s",
                exc,
            )
            return None

        if not self._initialized:
            self.initialize()

        if sample_rate != 16000:
            logger.warning(
                "VoiceService expects 16 kHz audio; received %s",
                sample_rate,
            )

        try:
            self._vad.reset()
        except Exception:
            logger.exception(
                "Could not reset VAD"
            )

        chunk_samples = 512

        preroll: deque[np.ndarray] = deque(
            maxlen=_PREROLL_CHUNKS
        )

        audio_buffer: list[np.ndarray] = []

        speech_confirmed = False
        silence_after_speech_ms = 0

        try:
            with sd.InputStream(
                samplerate=sample_rate,
                channels=1,
                dtype="float32",
            ) as stream:

                max_chunks = max(
                    1,
                    int(
                        max_duration_sec
                        * sample_rate
                        / chunk_samples
                    ),
                )

                for _ in range(max_chunks):

                    try:
                        chunk, overflowed = stream.read(
                            chunk_samples
                        )
                    except Exception:
                        logger.exception(
                            "Microphone read failed"
                        )
                        break

                    if overflowed:
                        logger.debug(
                            "Microphone input overflow detected"
                        )

                    chunk_flat = self._sanitize_audio(
                        chunk
                    )

                    if chunk_flat.size == 0:
                        continue

                    try:
                        vad_result = (
                            self._vad.process_chunk(
                                chunk_flat
                            )
                        )
                    except Exception:
                        logger.exception(
                            "VAD processing failed"
                        )
                        continue

                    # --------------------------------------------------
                    # BEFORE SPEECH CONFIRMATION
                    # --------------------------------------------------

                    if not speech_confirmed:

                        preroll.append(
                            chunk_flat.copy()
                        )

                        if vad_result.get(
                            "speech_started",
                            False,
                        ):
                            speech_confirmed = True

                            # Preserve the beginning of speech.
                            audio_buffer.extend(
                                list(preroll)
                            )

                            preroll.clear()

                        continue

                    # --------------------------------------------------
                    # CONFIRMED SPEECH
                    # --------------------------------------------------

                    audio_buffer.append(
                        chunk_flat.copy()
                    )

                    if vad_result.get(
                        "is_speech",
                        False,
                    ):
                        silence_after_speech_ms = 0

                    else:
                        silence_after_speech_ms += int(
                            chunk_samples
                            * 1000
                            / sample_rate
                        )

                        if silence_after_speech_ms >= (
                            settings.silence_duration_ms
                        ):
                            break

        except Exception:
            logger.exception(
                "Microphone recording error"
            )
            return None

        # --------------------------------------------------------------
        # FINAL AUDIO
        # --------------------------------------------------------------

        if not speech_confirmed:
            return None

        if not audio_buffer:
            return None

        try:
            audio = np.concatenate(
                audio_buffer
            )
        except Exception:
            logger.exception(
                "Could not concatenate recorded audio"
            )
            return None

        audio = self._preprocess_audio(
            audio
        )

        if audio.size == 0:
            return None

        # Reject impossibly short recordings.
        minimum_samples = int(
            sample_rate * 0.10
        )

        if audio.size < minimum_samples:
            logger.debug(
                "Ignoring extremely short recording: %d samples",
                audio.size,
            )
            return None

        return audio

    # ------------------------------------------------------------------
    # STATUS
    # ------------------------------------------------------------------

    @property
    def is_ready(self) -> bool:
        """Whether VoiceService and STT are ready."""
        return (
            self._initialized
            and self._stt.is_ready
        )