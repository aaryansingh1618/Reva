"""OCR text extraction service using Pytesseract and Pillow."""

from __future__ import annotations

import io
import logging
from PIL import Image

logger = logging.getLogger(__name__)


class OCRService:
    """
    OCR Service:
    - Extracts raw text from images or screen captures using Tesseract OCR.
    - Gracefully degrades if Tesseract binary is not installed on OS.
    """

    def __init__(self) -> None:
        self._available = False

    def initialize(self) -> None:
        """Check if pytesseract is available."""
        try:
            import pytesseract
            self._available = True
            logger.info("Pytesseract OCR service ready")
        except Exception as e:
            logger.warning(f"Pytesseract not available: {e}")
            self._available = False

    def extract_text(self, image_bytes: bytes) -> str:
        """
        Extract text from image bytes.
        """
        try:
            import pytesseract

            img = Image.open(io.BytesIO(image_bytes))
            text = pytesseract.image_to_string(img)
            return text.strip()
        except Exception as e:
            logger.warning(f"OCR extraction error or Tesseract binary missing: {e}")
            return "(OCR extraction unavailable - ensure Tesseract-OCR is installed on host OS)"
