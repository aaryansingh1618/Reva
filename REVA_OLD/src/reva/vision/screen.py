"""Screen capture service using MSS and Pillow."""

from __future__ import annotations

import io
import logging
from PIL import Image

logger = logging.getLogger(__name__)


class ScreenCaptureService:
    """
    Screen Capture Service:
    - Captures screenshots of active displays or windows.
    - Encodes frames into PNG/JPEG bytes for OCR and Vision LLM processing.
    """

    @staticmethod
    def capture_screen(monitor_index: int = 1) -> bytes:
        """
        Capture the current display screenshot as PNG bytes.
        """
        try:
            import mss

            with mss.MSS() as sct:
                monitors = sct.monitors
                mon = monitors[monitor_index] if len(monitors) > monitor_index else monitors[0]
                sct_img = sct.grab(mon)

                img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                return buf.getvalue()
        except Exception as e:
            logger.error(f"Failed to capture screen: {e}")
            # Fallback to empty 1x1 image bytes
            img = Image.new("RGB", (100, 100), color=(0, 0, 0))
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            return buf.getvalue()
