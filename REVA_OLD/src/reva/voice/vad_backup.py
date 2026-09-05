"""Voice Activity Detection using Silero VAD."""

from __future__ import annotations

import logging
from collections import deque

import numpy as np

logger = logging.getLogger(__name__)


class VoiceActivityDetector:
    """
    Detects speech in audio using Silero VAD.

    Processes audio in small chunks (32ms windows at 16kHz with 512 samples)
    and determines whether each chunk contains speech.  Tracks speech state
    to detect start and end of utterances.

    Safety guarantees:
    - If the Silero model is not loaded, is_speech() returns **False**.
    - If VAD inference raises an exception, is_speech() returns **False**.
    - Speech is only confirmed after ``start_confirmation_chunks``
      consecutive speech-positive chunks (default 3 ≈ 96ms).
    """

    def __init__(
        self,
        threshold: float = 0.5,
        silence_duration_ms: int = 500,
        start_confirmation_chunks: int = 3,
    ) -> None:
        self._threshold = threshold
        self._silence_duration_ms = silence_duration_ms
        self._start_confirmation_chunks = start_confirmation_chunks
        self._model = None
        self._is_speaking = False
        self._silence_samples = 0
        self._consecutive_speech = 0
        self._sample_rate = 16000
        # Silence threshold in number of samples
        self._silence_threshold = int(self._sample_rate * silence_duration_ms / 1000)

    def initialize(self) -> None:
        """Load the Silero VAD model."""
        try:
            import torch

            model, _ = torch.hub.load(
                repo_or_dir="snakers4/silero-vad",
                model="silero_vad",
                force_reload=False,
                trust_repo=True,
            )
            self._model = model
            logger.info("Silero VAD model loaded successfully")
        except Exception as e:
            logger.warning(f"Could not load Silero VAD: {e}. VAD will be disabled.")
            self._model = None

    def is_speech(self, audio_chunk: np.ndarray) -> bool:
        """
        Check if an audio chunk contains speech.

        Args:
            audio_chunk: numpy array of float32 audio samples at 16kHz

        Returns:
            True if speech is detected.
            False if the VAD model is unavailable or inference fails.
        """
        if self._model is None:
            # VAD not available — do NOT assume speech.
            return False

        try:
            import torch

            # Ensure correct dtype and shape
            if audio_chunk.dtype != np.float32:
                audio_chunk = audio_chunk.astype(np.float32)

            tensor = torch.from_numpy(audio_chunk)
            confidence = self._model(tensor, self._sample_rate).item()
            return confidence > self._threshold
        except Exception as e:
            logger.debug(f"VAD error: {e}")
            # Inference failure — do NOT assume speech.
            return False

    def process_chunk(self, audio_chunk: np.ndarray) -> dict:
        """
        Process an audio chunk and track speech state transitions.

        Returns a dict with:
        - is_speech: whether this chunk contains speech
        - speech_started: True if speech just began (after confirmation)
        - speech_ended: True if speech just ended (after silence threshold)
        """
        has_speech = self.is_speech(audio_chunk)

        result = {
            "is_speech": has_speech,
            "speech_started": False,
            "speech_ended": False,
        }

        if has_speech:
            self._silence_samples = 0
            if not self._is_speaking:
                self._consecutive_speech += 1
                if self._consecutive_speech >= self._start_confirmation_chunks:
                    self._is_speaking = True
                    result["speech_started"] = True
        else:
            # Reset consecutive counter when a non-speech chunk arrives
            # (only matters before speech is confirmed)
            if not self._is_speaking:
                self._consecutive_speech = 0

            if self._is_speaking:
                self._silence_samples += len(audio_chunk)
                if self._silence_samples >= self._silence_threshold:
                    self._is_speaking = False
                    self._silence_samples = 0
                    self._consecutive_speech = 0
                    result["speech_ended"] = True

        return result

    def reset(self) -> None:
        """Reset speech tracking state."""
        self._is_speaking = False
        self._silence_samples = 0
        self._consecutive_speech = 0
        if self._model is not None:
            self._model.reset_states()

    @property
    def is_speaking(self) -> bool:
        """Whether the user is currently speaking."""
        return self._is_speaking
