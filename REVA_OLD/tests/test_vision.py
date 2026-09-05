"""Tests for System 6: Vision Engine."""

from __future__ import annotations

import pytest

from reva.vision.ocr import OCRService
from reva.vision.screen import ScreenCaptureService
from reva.vision.service import VisionService


class TestScreenCaptureService:
    def test_capture_screen_returns_bytes(self):
        screen_bytes = ScreenCaptureService.capture_screen()
        assert isinstance(screen_bytes, bytes)
        assert len(screen_bytes) > 0


class TestOCRService:
    def test_ocr_extract_text(self):
        ocr = OCRService()
        ocr.initialize()
        # Pass small black 10x10 image bytes
        from PIL import Image
        import io

        img = Image.new("RGB", (50, 50), color=(255, 255, 255))
        buf = io.BytesIO()
        img.save(buf, format="PNG")

        extracted = ocr.extract_text(buf.getvalue())
        assert isinstance(extracted, str)


class TestVisionService:
    @pytest.mark.asyncio
    async def test_analyze_current_screen(self):
        service = VisionService()
        res = await service.analyze_current_screen("Check for errors")

        assert "ocr_text" in res
        assert "analysis" in res
        assert "timestamp" in res
        assert isinstance(res["analysis"], str)
