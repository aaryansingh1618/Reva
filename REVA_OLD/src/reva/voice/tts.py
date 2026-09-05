"""Text-to-Speech using Piper TTS."""

from __future__ import annotations

import logging
import subprocess
import tempfile
from pathlib import Path

from reva.config import settings

logger = logging.getLogger(__name__)


class TextToSpeech:
    """
    Wraps Piper TTS for fast, offline text-to-speech synthesis.

    Piper runs as a subprocess — it's a compiled binary that reads text
    from stdin and writes WAV audio to a file.
    """

    def __init__(self, model_name: str | None = None) -> None:
        self._model_name = model_name or settings.tts_model
        self._model_path: Path | None = None
        self._is_available = False

    def initialize(self) -> None:
        """Check if Piper is available and locate the voice model."""
        # Check if piper CLI is available
        try:
            result = subprocess.run(
                ["piper", "--help"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            self._is_available = True
            logger.info("Piper TTS is available")
        except (FileNotFoundError, subprocess.TimeoutExpired):
            logger.warning(
                "Piper TTS not found. Install it with: pip install piper-tts\n"
                "TTS will be disabled until Piper is available."
            )
            self._is_available = False
            return

        # Look for the model in the voice models directory
        models_dir = Path(settings.voice_models_dir)
        model_file = models_dir / f"{self._model_name}.onnx"
        if model_file.exists():
            self._model_path = model_file
            logger.info(f"TTS model found: {self._model_path}")
        else:
            logger.info(
                f"TTS model '{self._model_name}' not found at {model_file}. "
                f"You can download it with: piper --download-dir {models_dir} --model {self._model_name}"
            )

    def synthesize(self, text: str) -> bytes | None:
        """
        Convert text to speech audio (WAV format).

        Args:
            text: The text to speak

        Returns:
            WAV audio bytes, or None if TTS is unavailable
        """
        if not self._is_available:
            logger.warning("TTS not available — returning None")
            return None

        try:
            # Create a temporary output file
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                output_path = tmp.name

            # Build piper command
            cmd = ["piper", "--output_file", output_path]
            if self._model_path:
                cmd.extend(["--model", str(self._model_path)])
            else:
                cmd.extend(["--model", self._model_name])

            # Run piper with text on stdin
            process = subprocess.run(
                cmd,
                input=text,
                capture_output=True,
                text=True,
                timeout=30,
            )

            if process.returncode != 0:
                logger.error(f"Piper TTS error: {process.stderr}")
                return None

            # Read the output WAV
            output_file = Path(output_path)
            if output_file.exists():
                audio_bytes = output_file.read_bytes()
                output_file.unlink()
                return audio_bytes

            return None

        except subprocess.TimeoutExpired:
            logger.error("Piper TTS timed out")
            return None
        except Exception as e:
            logger.error(f"TTS synthesis error: {e}")
            return None

    @property
    def is_ready(self) -> bool:
        return self._is_available
