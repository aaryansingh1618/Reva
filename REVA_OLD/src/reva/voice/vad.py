"""Robust Voice Activity Detection using Silero VAD."""

from __future__ import annotations

import logging

import numpy as np

logger = logging.getLogger(__name__)


class VoiceActivityDetector:
    """
    Robust VAD state machine.

    Pipeline:
        microphone chunk
            -> Silero probability
            -> speech confirmation
            -> confirmed speech
            -> silence detection
            -> speech end

    Safety principle:
        If VAD is unavailable or inference fails, return False.
        Never treat unknown/noisy audio as speech.
    """

    def __init__(
        self,
        threshold: float = 0.5,
        silence_duration_ms: int = 500,
        start_confirmation_chunks: int = 3,
    ) -> None:
        self._threshold = float(threshold)
        self._silence_duration_ms = int(silence_duration_ms)

        # Number of consecutive positive chunks required
        # before speech is considered real.
        self._start_confirmation_chunks = max(
            1, int(start_confirmation_chunks)
        )

        self._model = None

        self._is_speaking = False

        # Silence accumulated after confirmed speech.
        self._silence_samples = 0

        # Consecutive speech-positive chunks.
        self._consecutive_speech = 0

        self._sample_rate = 16000

        self._silence_threshold = int(
            self._sample_rate * self._silence_duration_ms / 1000
        )

    # ------------------------------------------------------------------
    # INITIALIZATION
    # ------------------------------------------------------------------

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

        except Exception as exc:
            logger.warning(
                "Could not load Silero VAD: %s. "
                "VAD will remain safely disabled.",
                exc,
            )
            self._model = None

    # ------------------------------------------------------------------
    # RAW SPEECH DETECTION
    # ------------------------------------------------------------------

    def is_speech(self, audio_chunk: np.ndarray) -> bool:
        """
        Determine whether one audio chunk contains speech.

        Returns False when:
        - model is unavailable
        - input is invalid
        - inference fails
        - confidence is below threshold
        """

        if self._model is None:
            return False

        if audio_chunk is None:
            return False

        if not isinstance(audio_chunk, np.ndarray):
            return False

        if audio_chunk.size == 0:
            return False

        try:
            import torch

            # Always use float32.
            if audio_chunk.dtype != np.float32:
                audio_chunk = audio_chunk.astype(
                    np.float32,
                    copy=False,
                )

            # Flatten microphone data to mono.
            audio_chunk = np.asarray(
                audio_chunk,
                dtype=np.float32,
            ).reshape(-1)

            # Reject non-finite audio.
            if not np.all(np.isfinite(audio_chunk)):
                return False

            tensor = torch.from_numpy(audio_chunk)

            confidence = float(
                self._model(
                    tensor,
                    self._sample_rate,
                ).item()
            )

            if not np.isfinite(confidence):
                return False

            return confidence >= self._threshold

        except Exception as exc:
            logger.debug(
                "VAD inference failed: %s",
                exc,
            )
            return False

    # ------------------------------------------------------------------
    # STATE MACHINE
    # ------------------------------------------------------------------

    def process_chunk(self, audio_chunk: np.ndarray) -> dict:
        """
        Process one audio chunk.

        Returns:

            {
                "is_speech": bool,
                "speech_started": bool,
                "speech_ended": bool,
            }

        Important:
            `is_speech` means the CURRENT chunk is speech-positive.

            `speech_started` means speech has passed the confirmation
            requirement and has just become confirmed.

            `speech_ended` means confirmed speech has been followed
            by enough silence.
        """

        has_speech = self.is_speech(audio_chunk)

        result = {
            "is_speech": has_speech,
            "speech_started": False,
            "speech_ended": False,
        }

        # --------------------------------------------------------------
        # SPEECH CHUNK
        # --------------------------------------------------------------

        if has_speech:
            self._silence_samples = 0

            if not self._is_speaking:
                self._consecutive_speech += 1

                # Confirm only after N consecutive positive chunks.
                if (
                    self._consecutive_speech
                    >= self._start_confirmation_chunks
                ):
                    self._is_speaking = True
                    self._consecutive_speech = 0
                    result["speech_started"] = True

            else:
                # Already confirmed speech.
                self._consecutive_speech = 0

            return result

        # --------------------------------------------------------------
        # SILENCE CHUNK
        # --------------------------------------------------------------

        if not self._is_speaking:
            # Silence before speech confirmation cancels
            # the confirmation attempt.
            self._consecutive_speech = 0
            self._silence_samples = 0
            return result

        # Confirmed speech is active.
        chunk_size = (
            int(audio_chunk.size)
            if isinstance(audio_chunk, np.ndarray)
            else 0
        )

        self._silence_samples += chunk_size

        if self._silence_samples >= self._silence_threshold:
            self._is_speaking = False
            self._silence_samples = 0
            self._consecutive_speech = 0

            result["speech_ended"] = True

        return result

    # ------------------------------------------------------------------
    # RESET
    # ------------------------------------------------------------------

    def reset(self) -> None:
        """Completely reset VAD state."""

        self._is_speaking = False
        self._silence_samples = 0
        self._consecutive_speech = 0

        if self._model is not None:
            try:
                self._model.reset_states()
            except Exception as exc:
                logger.debug(
                    "Could not reset Silero VAD state: %s",
                    exc,
                )

    # ------------------------------------------------------------------
    # STATUS
    # ------------------------------------------------------------------

    @property
    def is_speaking(self) -> bool:
        """Whether confirmed speech is currently active."""
        return self._is_speaking