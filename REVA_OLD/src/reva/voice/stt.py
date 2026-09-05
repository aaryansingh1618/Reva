"""Speech-to-Text using Faster-Whisper.

Supports:
- English
- Hindi
- Hinglish
- Automatic language detection
- Anti-hallucination filtering
- English/Hindi fallback when auto-detection is unreliable
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

from reva.config import settings

logger = logging.getLogger(__name__)

SUPPORTED_LANGUAGES: set[str] = {"en", "hi"}


class SpeechToText:
    """High-quality local speech recognition using Faster-Whisper."""

    def __init__(
        self,
        model_size: str | None = None,
        compute_type: str | None = None,
        language: str | None = None,
    ) -> None:
        self._model_size = model_size or settings.whisper_model_size
        self._compute_type = compute_type or settings.whisper_compute_type
        self._language = language or settings.whisper_language
        self._model: Any = None

    # ============================================================
    # INITIALIZATION
    # ============================================================

    def initialize(self) -> None:
        """Load Faster-Whisper."""
        if self._model is not None:
            return

        try:
            from faster_whisper import WhisperModel

            device = "cpu"
            compute_type = self._compute_type

            try:
                import torch

                if torch.cuda.is_available():
                    device = "cuda"

                    if compute_type == "int8":
                        compute_type = "float16"

                    logger.info(
                        "CUDA detected — using GPU for STT (%s)",
                        compute_type,
                    )

            except ImportError:
                pass

            self._model = WhisperModel(
                self._model_size,
                device=device,
                compute_type=compute_type,
            )

            logger.info(
                "Whisper model '%s' loaded (%s, %s)",
                self._model_size,
                device,
                compute_type,
            )

        except Exception as e:
            logger.error(
                "Could not load Whisper model: %s",
                e,
            )
            self._model = None

    # ============================================================
    # LANGUAGE
    # ============================================================

    def _normalize_language(
        self,
        language: str | None = None,
    ) -> str | None:
        """Normalize language.

        If no language is explicitly supplied, use the configured
        Reva language.

        'auto' means Whisper automatic detection -> None.
        """

        lang = self._language if language is None else language

        if lang is None:
            return None

        lang = lang.strip().lower()

        if lang in {"", "auto"}:
            return None

        if lang in {
            "en",
            "eng",
            "english",
            "en-us",
            "en_us",
        }:
            return "en"

        if lang in {
            "hi",
            "hin",
            "hindi",
            "hi-in",
            "hi_in",
            "hinglish",
        }:
            return "hi"

        # Preserve explicitly supplied valid language codes.
        return lang

    # ============================================================
    # SINGLE WHISPER ATTEMPT
    # ============================================================

    def _transcribe_once(
        self,
        audio_source: str,
        language: str | None,
    ):
        """Run one Faster-Whisper transcription attempt."""

        if self._model is None:
            raise RuntimeError(
                "STT model not initialized. Call initialize() first."
            )

        segments_gen, info = self._model.transcribe(
            audio_source,
            language=language,
            task="transcribe",

            # Decoding
            beam_size=5,
            best_of=5,
            temperature=0.0,

            # Context
            condition_on_previous_text=False,

            # Anti-hallucination
            no_speech_threshold=0.6,
            log_prob_threshold=-1.0,
            compression_ratio_threshold=2.4,

            # VAD
            vad_filter=True,
            vad_parameters={
                "min_silence_duration_ms": 700,
                "min_speech_duration_ms": 250,
            },
        )

        segments = list(segments_gen)

        accepted: list[dict[str, Any]] = []

        for seg in segments:
            text = (getattr(seg, "text", "") or "").strip()

            if not text:
                continue

            no_speech = float(
                getattr(seg, "no_speech_prob", 0.0)
            )

            avg_logprob = float(
                getattr(seg, "avg_logprob", -10.0)
            )

            compression = float(
                getattr(seg, "compression_ratio", 0.0)
            )

            # Reject likely non-speech.
            if no_speech >= 0.70:
                logger.debug(
                    "Rejecting segment: no_speech=%.2f text=%r",
                    no_speech,
                    text,
                )
                continue

            # Reject very low-confidence transcription.
            if avg_logprob < -1.2:
                logger.debug(
                    "Rejecting segment: logprob=%.2f text=%r",
                    avg_logprob,
                    text,
                )
                continue

            # Reject repetitive Whisper hallucinations.
            if compression > 2.8:
                logger.debug(
                    "Rejecting segment: compression=%.2f text=%r",
                    compression,
                    text,
                )
                continue

            accepted.append(
                {
                    "text": text,
                    "logprob": avg_logprob,
                    "no_speech": no_speech,
                    "compression": compression,
                }
            )

        text = " ".join(
            item["text"] for item in accepted
        ).strip()

        if not accepted:
            score = -999.0
        else:
            avg_logprob = sum(
                item["logprob"]
                for item in accepted
            ) / len(accepted)

            avg_no_speech = sum(
                item["no_speech"]
                for item in accepted
            ) / len(accepted)

            score = avg_logprob - avg_no_speech

        return text, info, score

    # ============================================================
    # REPETITION DETECTION
    # ============================================================

    @staticmethod
    def _is_repetitive(text: str) -> bool:
        """Detect obvious repetitive hallucinations."""

        words = text.lower().split()

        if len(words) <= 4:
            return False

        trigrams = [
            " ".join(words[i:i + 3])
            for i in range(len(words) - 2)
        ]

        if not trigrams:
            return False

        unique = set(trigrams)

        repetition_ratio = (
            1.0 - len(unique) / len(trigrams)
        )

        return repetition_ratio >= 0.5

    # ============================================================
    # RAW TRANSCRIPTION
    # ============================================================

    def _transcribe_raw(
        self,
        audio_source: str,
        language: str | None = None,
    ):
        """Transcribe audio and handle language detection."""

        if self._model is None:
            raise RuntimeError(
                "STT model not initialized. Call initialize() first."
            )

        requested_language = self._normalize_language(language)

        # --------------------------------------------------------
        # EXPLICIT LANGUAGE
        # --------------------------------------------------------

        if requested_language is not None:
            text, info, _score = self._transcribe_once(
                audio_source,
                requested_language,
            )

            if text and not self._is_repetitive(text):
                detected = getattr(
                    info,
                    "language",
                    None,
                )

                logger.debug(
                    "STT forced language=%s detected=%s text=%s",
                    requested_language,
                    detected,
                    text,
                )

                return text, info

            return "", info

        # --------------------------------------------------------
        # AUTO DETECTION
        # IMPORTANT:
        # First Whisper call MUST receive language=None.
        # --------------------------------------------------------

        text, info, score = self._transcribe_once(
            audio_source,
            None,
        )

        detected_language = getattr(
            info,
            "language",
            None,
        )

        detected_probability = float(
            getattr(
                info,
                "language_probability",
                0.0,
            )
            or 0.0
        )

        # --------------------------------------------------------
        # GOOD AUTO RESULT
        # --------------------------------------------------------

        if (
            text
            and not self._is_repetitive(text)
            and detected_language in SUPPORTED_LANGUAGES
        ):
            logger.debug(
                "STT auto detection: language=%s "
                "probability=%.2f score=%.3f text=%s",
                detected_language,
                detected_probability,
                score,
                text,
            )

            return text, info

        # --------------------------------------------------------
        # EMPTY RESULT
        #
        # Do NOT retry if Whisper produced no usable text.
        # This is important for avoiding false detections.
        # --------------------------------------------------------

        if not text:
            logger.debug(
                "STT produced no usable transcription; "
                "skipping language fallback."
            )
            return "", info

        # --------------------------------------------------------
        # UNRELIABLE LANGUAGE
        # Only now try English/Hindi.
        # --------------------------------------------------------

        if (
            detected_language not in SUPPORTED_LANGUAGES
            or detected_probability < 0.60
        ):
            logger.warning(
                "Whisper auto detection unreliable "
                "(lang=%s prob=%.2f). "
                "Retrying English/Hindi.",
                detected_language,
                detected_probability,
            )

            candidates: list[
                tuple[str, Any, float, str]
            ] = []

            for fallback_language in ("en", "hi"):
                try:
                    (
                        candidate_text,
                        candidate_info,
                        candidate_score,
                    ) = self._transcribe_once(
                        audio_source,
                        fallback_language,
                    )

                    if not candidate_text:
                        continue

                    if self._is_repetitive(
                        candidate_text
                    ):
                        continue

                    candidates.append(
                        (
                            candidate_text,
                            candidate_info,
                            candidate_score,
                            fallback_language,
                        )
                    )

                except Exception as e:
                    logger.debug(
                        "Fallback %s failed: %s",
                        fallback_language,
                        e,
                    )

            if candidates:
                candidates.sort(
                    key=lambda item: item[2],
                    reverse=True,
                )

                (
                    best_text,
                    best_info,
                    best_score,
                    best_language,
                ) = candidates[0]

                logger.info(
                    "STT fallback selected language=%s "
                    "score=%.3f text=%s",
                    best_language,
                    best_score,
                    best_text,
                )

                return best_text, best_info

            return "", info

        # --------------------------------------------------------
        # Valid language but repetitive/low quality text.
        # Reject it instead of hallucinating.
        # --------------------------------------------------------

        logger.debug(
            "STT rejected low-quality auto transcription: %r",
            text,
        )

        return "", info

    # ============================================================
    # PUBLIC TRANSCRIBE
    # ============================================================

    def transcribe(
        self,
        audio_data: bytes | np.ndarray,
        language: str | None = None,
    ) -> str:
        """Transcribe WAV bytes or 16 kHz numpy audio."""

        if self._model is None:
            raise RuntimeError(
                "STT model not initialized. "
                "Call initialize() first."
            )

        audio_path: str | None = None

        try:
            if isinstance(audio_data, np.ndarray):
                audio_path = self._array_to_temp_wav(
                    audio_data
                )

            elif isinstance(audio_data, bytes):
                audio_path = self._bytes_to_temp_file(
                    audio_data
                )

            else:
                raise ValueError(
                    f"Unsupported audio_data type: "
                    f"{type(audio_data)}"
                )

            text, _info = self._transcribe_raw(
                audio_path,
                language,
            )

            return text.strip()

        except Exception as e:
            logger.error(
                "Transcription error: %s",
                e,
            )
            return ""

        finally:
            if audio_path:
                try:
                    Path(audio_path).unlink(
                        missing_ok=True
                    )
                except Exception:
                    pass

    # ============================================================
    # FILE TRANSCRIPTION
    # ============================================================

    def transcribe_file(
        self,
        file_path: str,
        language: str | None = None,
    ) -> str:
        """Transcribe an audio file."""

        if self._model is None:
            raise RuntimeError(
                "STT model not initialized. "
                "Call initialize() first."
            )

        text, _info = self._transcribe_raw(
            file_path,
            language,
        )

        return text.strip()

    # ============================================================
    # WAV HELPERS
    # ============================================================

    @staticmethod
    def _array_to_temp_wav(
        audio: np.ndarray,
        sample_rate: int = 16000,
    ) -> str:
        """Convert numpy audio into temporary WAV."""

        from scipy.io import wavfile

        audio = np.asarray(audio)

        if audio.ndim > 1:
            audio = audio.flatten()

        if np.issubdtype(
            audio.dtype,
            np.floating,
        ):
            audio = np.clip(
                audio,
                -1.0,
                1.0,
            )

            audio_int16 = (
                audio * 32767
            ).astype(np.int16)

        else:
            audio_int16 = audio.astype(
                np.int16
            )

        tmp = tempfile.NamedTemporaryFile(
            suffix=".wav",
            delete=False,
        )

        try:
            wavfile.write(
                tmp.name,
                sample_rate,
                audio_int16,
            )
        finally:
            tmp.close()

        return tmp.name

    @staticmethod
    def _bytes_to_temp_file(
        audio_bytes: bytes,
    ) -> str:
        """Write WAV bytes to temporary file."""

        tmp = tempfile.NamedTemporaryFile(
            suffix=".wav",
            delete=False,
        )

        try:
            tmp.write(audio_bytes)
        finally:
            tmp.close()

        return tmp.name

    # ============================================================
    # STATUS
    # ============================================================

    @property
    def is_ready(self) -> bool:
        """Return True when Whisper is loaded."""

        return self._model is not None
