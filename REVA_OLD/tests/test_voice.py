"""Tests for the Voice Engine components."""

from __future__ import annotations

import numpy as np
import pytest

from reva.voice.vad import VoiceActivityDetector


class TestVoiceActivityDetector:
    """Tests for VoiceActivityDetector safety and speech-start confirmation."""

    def test_initialization(self):
        vad = VoiceActivityDetector(threshold=0.5, silence_duration_ms=500)
        assert vad._threshold == 0.5
        assert not vad.is_speaking

    def test_initialization_default_confirmation(self):
        vad = VoiceActivityDetector()
        assert vad._start_confirmation_chunks == 3

    # --- VAD safety ---

    def test_vad_unavailable_returns_false(self):
        """Without Silero model, is_speech() must return False (safe default)."""
        vad = VoiceActivityDetector()
        chunk = np.zeros(512, dtype=np.float32)
        assert vad.is_speech(chunk) is False

    def test_vad_exception_returns_false(self):
        """If VAD inference raises, is_speech() must return False."""
        vad = VoiceActivityDetector()
        # Set a fake model that raises on call
        class _BrokenModel:
            def __call__(self, *a, **kw):
                raise RuntimeError("inference failed")
        vad._model = _BrokenModel()
        chunk = np.zeros(512, dtype=np.float32)
        assert vad.is_speech(chunk) is False

    # --- Speech-start confirmation ---

    def test_single_speech_chunk_no_speech_started(self):
        """One speech-positive chunk must NOT trigger speech_started."""
        vad = VoiceActivityDetector(start_confirmation_chunks=3)
        # Simulate a model that always returns speech
        class _AlwaysSpeech:
            def __call__(self, t, sr):
                class _V:
                    def item(self_inner):
                        return 0.9
                return _V()
            def reset_states(self):
                pass
        vad._model = _AlwaysSpeech()

        chunk = np.zeros(512, dtype=np.float32)
        r = vad.process_chunk(chunk)
        assert r["is_speech"] is True
        assert r["speech_started"] is False  # only 1 chunk
        assert not vad.is_speaking

    def test_three_consecutive_speech_chunks_trigger_started(self):
        """Three consecutive speech chunks must trigger speech_started."""
        vad = VoiceActivityDetector(start_confirmation_chunks=3)
        class _AlwaysSpeech:
            def __call__(self, t, sr):
                class _V:
                    def item(self_inner):
                        return 0.9
                return _V()
            def reset_states(self):
                pass
        vad._model = _AlwaysSpeech()

        chunk = np.zeros(512, dtype=np.float32)
        r1 = vad.process_chunk(chunk)
        r2 = vad.process_chunk(chunk)
        r3 = vad.process_chunk(chunk)

        assert r1["speech_started"] is False
        assert r2["speech_started"] is False
        assert r3["speech_started"] is True
        assert vad.is_speaking

    def test_interrupted_speech_resets_confirmation(self):
        """A silence chunk between speech chunks resets the confirmation counter."""
        call_count = 0
        class _AlternatingSpeech:
            def __call__(self, t, sr):
                nonlocal call_count
                call_count += 1
                # speech, silence, speech, speech
                is_speech = call_count != 2
                class _V:
                    def item(self_inner):
                        return 0.9 if is_speech else 0.1
                return _V()
            def reset_states(self):
                pass

        vad = VoiceActivityDetector(start_confirmation_chunks=3)
        vad._model = _AlternatingSpeech()

        chunk = np.zeros(512, dtype=np.float32)
        r1 = vad.process_chunk(chunk)  # speech
        r2 = vad.process_chunk(chunk)  # silence — resets counter
        r3 = vad.process_chunk(chunk)  # speech (counter=1)
        r4 = vad.process_chunk(chunk)  # speech (counter=2)

        assert r1["speech_started"] is False
        assert r2["speech_started"] is False
        assert r3["speech_started"] is False
        assert r4["speech_started"] is False  # only 2 consecutive, not 3
        assert not vad.is_speaking

    # --- Silence after speech ---

    def test_silence_after_speech_triggers_ended(self):
        """Sufficient silence after confirmed speech triggers speech_ended."""
        vad = VoiceActivityDetector(
            start_confirmation_chunks=1,  # fast confirm for testing
            silence_duration_ms=32,  # ~1 chunk of silence at 512 samples/16kHz
        )
        class _Controllable:
            def __init__(self_inner):
                self_inner.return_speech = True
            def __call__(self_inner, t, sr):
                class _V:
                    def item(self2):
                        return 0.9 if self_inner.return_speech else 0.1
                return _V()
            def reset_states(self_inner):
                pass

        ctrl = _Controllable()
        vad._model = ctrl

        chunk = np.zeros(512, dtype=np.float32)

        # Confirm speech
        r = vad.process_chunk(chunk)
        assert r["speech_started"] is True

        # Switch to silence
        ctrl.return_speech = False
        r = vad.process_chunk(chunk)
        assert r["speech_ended"] is True
        assert not vad.is_speaking

    # --- Reset ---

    def test_reset_clears_all_state(self):
        vad = VoiceActivityDetector()
        vad._is_speaking = True
        vad._silence_samples = 1000
        vad._consecutive_speech = 5

        vad.reset()
        assert not vad.is_speaking
        assert vad._silence_samples == 0
        assert vad._consecutive_speech == 0

    # --- process_chunk still returns correct dict ---

    def test_process_chunk_returns_dict(self):
        vad = VoiceActivityDetector()
        chunk = np.random.randn(512).astype(np.float32)
        result = vad.process_chunk(chunk)
        assert "is_speech" in result
        assert "speech_started" in result
        assert "speech_ended" in result


class TestListenForSpeech:
    """Tests for VoiceService.listen_for_speech pre-roll and confirmation gate."""

    def test_no_confirmed_speech_returns_none(self):
        """If speech is never confirmed, listen_for_speech returns None."""
        import sys
        from unittest.mock import MagicMock
        from reva.voice.service import VoiceService

        brain = MagicMock()
        svc = VoiceService(brain)
        svc._initialized = True

        # Make VAD always return no-speech (model=None → is_speech=False)
        svc._vad = VoiceActivityDetector()

        # Build a fake sounddevice module
        chunks_yielded = 0
        class _FakeStream:
            def __enter__(self_inner):
                return self_inner
            def __exit__(self_inner, *a):
                pass
            def read(self_inner, n):
                nonlocal chunks_yielded
                chunks_yielded += 1
                return np.zeros((n, 1), dtype=np.float32), None

        fake_sd = MagicMock()
        fake_sd.InputStream.return_value = _FakeStream()

        saved = sys.modules.get("sounddevice")
        sys.modules["sounddevice"] = fake_sd
        try:
            result = svc.listen_for_speech(max_duration_sec=0.05)
        finally:
            if saved is not None:
                sys.modules["sounddevice"] = saved
            else:
                sys.modules.pop("sounddevice", None)

        assert result is None

    def test_confirmed_speech_returns_audio(self):
        """When speech is confirmed, listen_for_speech returns audio array."""
        import sys
        from unittest.mock import MagicMock
        from reva.voice.service import VoiceService

        brain = MagicMock()
        svc = VoiceService(brain)
        svc._initialized = True

        # Use a VAD that confirms speech after 1 chunk, then goes silent
        vad = VoiceActivityDetector(start_confirmation_chunks=1, silence_duration_ms=32)
        class _SpeechThenSilence:
            def __init__(self_inner):
                self_inner.calls = 0
            def __call__(self_inner, t, sr):
                self_inner.calls += 1
                class _V:
                    def item(self2):
                        return 0.9 if self_inner.calls <= 5 else 0.1
                return _V()
            def reset_states(self_inner):
                pass

        vad._model = _SpeechThenSilence()
        svc._vad = vad

        class _FakeStream:
            def __enter__(self_inner):
                return self_inner
            def __exit__(self_inner, *a):
                pass
            def read(self_inner, n):
                return np.ones((n, 1), dtype=np.float32) * 0.5, None

        fake_sd = MagicMock()
        fake_sd.InputStream.return_value = _FakeStream()

        saved = sys.modules.get("sounddevice")
        sys.modules["sounddevice"] = fake_sd
        try:
            result = svc.listen_for_speech(max_duration_sec=1.0)
        finally:
            if saved is not None:
                sys.modules["sounddevice"] = saved
            else:
                sys.modules.pop("sounddevice", None)

        assert result is not None
        assert isinstance(result, np.ndarray)
        assert len(result) > 0


class TestSpeechToText:
    """Tests for SpeechToText transcription reliability."""

    def test_not_initialized_raises(self):
        from reva.voice.stt import SpeechToText

        stt = SpeechToText()
        with pytest.raises(RuntimeError, match="not initialized"):
            stt.transcribe(b"fake audio data")

    def test_is_ready_false_before_init(self):
        from reva.voice.stt import SpeechToText

        stt = SpeechToText()
        assert not stt.is_ready

    # --- language normalization ---

    def test_auto_language_normalizes_to_none(self):
        """whisper_language='auto' must resolve to language=None for faster-whisper."""
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        assert stt._normalize_language() is None

    def test_explicit_language_passthrough(self):
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="en")
        assert stt._normalize_language() == "en"

    def test_override_language_takes_precedence(self):
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        assert stt._normalize_language("hi") == "hi"

    # --- transcription parameters ---

    def test_transcribe_passes_correct_params(self):
        """Verify anti-hallucination Whisper params and tighter VAD."""
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "en"
        mock_info.language_probability = 0.95

        mock_model.transcribe.return_value = (iter([]), mock_info)
        stt._model = mock_model

        stt.transcribe(b"fake wav bytes")

        call_kwargs = mock_model.transcribe.call_args[1]
        assert call_kwargs["language"] is None, "auto should pass language=None"
        assert call_kwargs["task"] == "transcribe"
        assert call_kwargs["beam_size"] == 5
        assert call_kwargs["temperature"] == 0.0
        assert call_kwargs["condition_on_previous_text"] is False
        assert call_kwargs["no_speech_threshold"] == 0.6
        assert call_kwargs["log_prob_threshold"] == -1.0
        assert call_kwargs["compression_ratio_threshold"] == 2.4
        assert call_kwargs["vad_filter"] is True
        assert call_kwargs["vad_parameters"] == {
            "min_silence_duration_ms": 700,
            "min_speech_duration_ms": 250,
        }

    # --- empty/silent transcription ---

    def test_empty_segments_returns_empty_string(self):
        """Silent audio with no speech segments must return ''."""
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "en"
        mock_info.language_probability = 0.5

        mock_model.transcribe.return_value = (iter([]), mock_info)
        stt._model = mock_model

        result = stt.transcribe(b"silent audio bytes")
        assert result == ""

    def test_all_segments_no_speech_returns_empty(self):
        """When every segment has no_speech_prob >= 0.6, return ''."""
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "en"
        mock_info.language_probability = 0.7

        seg = MagicMock()
        seg.text = "They were pleased to open YouTube for me and play some soft music."
        seg.no_speech_prob = 0.85
        seg.avg_logprob = -0.5
        seg.compression_ratio = 1.2

        mock_model.transcribe.return_value = (iter([seg]), mock_info)
        stt._model = mock_model

        result = stt.transcribe(b"noise bytes")
        assert result == "", "High no_speech_prob segment must be rejected"

    def test_low_logprob_segment_rejected(self):
        """Segments with avg_logprob < -1.0 should be discarded."""
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "en"
        mock_info.language_probability = 0.6

        seg = MagicMock()
        seg.text = "the river, open music, and play."
        seg.no_speech_prob = 0.3
        seg.avg_logprob = -1.5
        seg.compression_ratio = 1.0

        mock_model.transcribe.return_value = (iter([seg]), mock_info)
        stt._model = mock_model

        result = stt.transcribe(b"garbled bytes")
        assert result == "", "Very low avg_logprob segment must be rejected"

    def test_high_compression_ratio_segment_rejected(self):
        """Segments with compression_ratio > 2.4 are rejected."""
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "en"
        mock_info.language_probability = 0.8

        seg = MagicMock()
        seg.text = "Listen to him. Listen to him. Listen to him."
        seg.no_speech_prob = 0.1
        seg.avg_logprob = -0.3
        seg.compression_ratio = 3.5

        mock_model.transcribe.return_value = (iter([seg]), mock_info)
        stt._model = mock_model

        result = stt.transcribe(b"repetitive bytes")
        assert result == "", "High compression_ratio segment must be rejected"

    # --- repetition detection ---

    def test_repetitive_hallucination_rejected(self):
        """Repetitive multi-segment output should be rejected."""
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "en"
        mock_info.language_probability = 0.7

        # Simulate multiple segments that individually pass quality checks
        # but together form a repetitive hallucination
        segs = []
        for _ in range(5):
            seg = MagicMock()
            seg.text = "it's done, it's done,"
            seg.no_speech_prob = 0.1
            seg.avg_logprob = -0.4
            seg.compression_ratio = 1.5
            segs.append(seg)

        mock_model.transcribe.return_value = (iter(segs), mock_info)
        stt._model = mock_model

        result = stt.transcribe(b"hallucination bytes")
        assert result == "", "Repetitive hallucination must be rejected"

    # --- legitimate short commands must pass ---

    def test_short_command_hello_reva_accepted(self):
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "en"
        mock_info.language_probability = 0.93

        seg = MagicMock()
        seg.text = "Hello Reva"
        seg.no_speech_prob = 0.05
        seg.avg_logprob = -0.3
        seg.compression_ratio = 1.0

        mock_model.transcribe.return_value = (iter([seg]), mock_info)
        stt._model = mock_model

        result = stt.transcribe(b"hello bytes")
        assert result == "Hello Reva"

    def test_short_command_stop_accepted(self):
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "en"
        mock_info.language_probability = 0.97

        seg = MagicMock()
        seg.text = "Stop"
        seg.no_speech_prob = 0.02
        seg.avg_logprob = -0.2
        seg.compression_ratio = 0.8

        mock_model.transcribe.return_value = (iter([seg]), mock_info)
        stt._model = mock_model

        result = stt.transcribe(b"stop bytes")
        assert result == "Stop"

    def test_short_command_yes_accepted(self):
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "en"
        mock_info.language_probability = 0.95

        seg = MagicMock()
        seg.text = "Yes"
        seg.no_speech_prob = 0.01
        seg.avg_logprob = -0.15
        seg.compression_ratio = 0.5

        mock_model.transcribe.return_value = (iter([seg]), mock_info)
        stt._model = mock_model

        result = stt.transcribe(b"yes bytes")
        assert result == "Yes"

    # --- English detection ---

    def test_english_detection_accepted(self):
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "en"
        mock_info.language_probability = 0.92

        seg = MagicMock()
        seg.text = "what is my schedule today"
        seg.no_speech_prob = 0.05
        seg.avg_logprob = -0.4
        seg.compression_ratio = 1.1

        mock_model.transcribe.return_value = (iter([seg]), mock_info)
        stt._model = mock_model

        result = stt.transcribe(b"english audio bytes")
        assert result == "what is my schedule today"

    # --- Hindi detection ---

    def test_hindi_detection_accepted(self):
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "hi"
        mock_info.language_probability = 0.88

        seg = MagicMock()
        seg.text = "kal college jaana hai"
        seg.no_speech_prob = 0.08
        seg.avg_logprob = -0.5
        seg.compression_ratio = 1.0

        mock_model.transcribe.return_value = (iter([seg]), mock_info)
        stt._model = mock_model

        result = stt.transcribe(b"hindi audio bytes")
        assert result == "kal college jaana hai"

    # --- unsupported language detection ---

    def test_unsupported_language_returns_empty(self):
        """If Whisper detects Russian, Arabic, etc., discard the transcription."""
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "ru"
        mock_info.language_probability = 0.6

        seg = MagicMock()
        seg.text = "какой-то текст"
        seg.no_speech_prob = 0.1
        seg.avg_logprob = -0.3
        seg.compression_ratio = 1.0

        mock_model.transcribe.return_value = (iter([seg]), mock_info)
        stt._model = mock_model

        result = stt.transcribe(b"noisy audio bytes")
        assert result == "", "Unsupported language transcription must be discarded"

    def test_unsupported_language_arabic_returns_empty(self):
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "ar"
        mock_info.language_probability = 0.4

        seg = MagicMock()
        seg.text = "نص عربي"
        seg.no_speech_prob = 0.1
        seg.avg_logprob = -0.3
        seg.compression_ratio = 1.0

        mock_model.transcribe.return_value = (iter([seg]), mock_info)
        stt._model = mock_model

        result = stt.transcribe(b"some bytes")
        assert result == ""

    # --- Hinglish / code-switching ---

    def test_hinglish_code_switching_preserved(self):
        """Hinglish detected as 'hi' or 'en' must pass through unchanged."""
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "hi"
        mock_info.language_probability = 0.75

        seg = MagicMock()
        seg.text = "Reva mera schedule batao"
        seg.no_speech_prob = 0.06
        seg.avg_logprob = -0.45
        seg.compression_ratio = 1.1

        mock_model.transcribe.return_value = (iter([seg]), mock_info)
        stt._model = mock_model

        result = stt.transcribe(b"hinglish bytes")
        assert result == "Reva mera schedule batao"

    def test_hinglish_open_chrome_preserved(self):
        """'Reva open Chrome' detected as English must pass through."""
        from unittest.mock import MagicMock
        from reva.voice.stt import SpeechToText

        stt = SpeechToText(language="auto")
        mock_model = MagicMock()

        mock_info = MagicMock()
        mock_info.language = "en"
        mock_info.language_probability = 0.91

        seg = MagicMock()
        seg.text = "Reva open Chrome"
        seg.no_speech_prob = 0.03
        seg.avg_logprob = -0.25
        seg.compression_ratio = 0.9

        mock_model.transcribe.return_value = (iter([seg]), mock_info)
        stt._model = mock_model

        result = stt.transcribe(b"command bytes")
        assert result == "Reva open Chrome"

    # --- _is_repetitive unit tests ---

    def test_is_repetitive_short_text_false(self):
        """Short text (<=3 words) is never flagged as repetitive."""
        from reva.voice.stt import SpeechToText

        assert SpeechToText._is_repetitive("Open Chrome") is False
        assert SpeechToText._is_repetitive("Yes") is False
        assert SpeechToText._is_repetitive("Play music now") is False

    def test_is_repetitive_actual_hallucination(self):
        """Highly repetitive text should be caught."""
        from reva.voice.stt import SpeechToText

        hallucination = "it's done it's done it's done it's done it's done"
        assert SpeechToText._is_repetitive(hallucination) is True

    def test_is_repetitive_normal_sentence_false(self):
        from reva.voice.stt import SpeechToText

        normal = "Can you please check my email and read the latest message"
        assert SpeechToText._is_repetitive(normal) is False

    # --- SUPPORTED_LANGUAGES constant ---

    def test_supported_languages_contains_en_and_hi(self):
        from reva.voice.stt import SUPPORTED_LANGUAGES

        assert "en" in SUPPORTED_LANGUAGES
        assert "hi" in SUPPORTED_LANGUAGES


class TestTextToSpeech:
    def test_not_available_returns_none(self):
        from reva.voice.tts import TextToSpeech

        tts = TextToSpeech()
        # Don't initialize — piper likely not available
        result = tts.synthesize("Hello world")
        assert result is None

    def test_is_ready_false_before_init(self):
        from reva.voice.tts import TextToSpeech

        tts = TextToSpeech()
        assert not tts.is_ready
