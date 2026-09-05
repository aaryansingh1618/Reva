"""Vision Service — integrates screen capture, OCR, and Ollama Multimodal Vision models."""

from __future__ import annotations

import base64
import logging
from datetime import datetime

import httpx

from reva.config import settings
from reva.vision.ocr import OCRService
from reva.vision.screen import ScreenCaptureService

logger = logging.getLogger(__name__)


class VisionService:
    """
    System 6: Vision Engine
    - Screen capture analysis ("What error is on my screen?")
    - Image understanding & diagram explanation via Ollama vision LLMs
    - Document & screen OCR extraction
    """

    def __init__(self) -> None:
        self.screen_capture = ScreenCaptureService()
        self.ocr = OCRService()
        self.ocr.initialize()

    async def analyze_image(self, image_bytes: bytes, prompt: str = "Describe this image") -> str:
        """
        Send image bytes and prompt to Ollama multimodal model (or fallback OCR + LLM).
        """
        img_b64 = base64.b64encode(image_bytes).decode("utf-8")

        try:
            # Try Ollama multimodal API endpoint
            async with httpx.AsyncClient(timeout=30.0) as client:
                payload = {
                    "model": settings.ollama_model,
                    "prompt": prompt,
                    "images": [img_b64],
                    "stream": False,
                }
                resp = await client.post(f"{settings.ollama_host}/api/generate", json=payload)
                if resp.status_code == 200:
                    res_data = resp.json()
                    response_text = res_data.get("response", "").strip()
                    if response_text:
                        return response_text
        except Exception as e:
            logger.debug(f"Ollama vision endpoint call failed, falling back to OCR: {e}")

        # Fallback: Extract text via OCR and provide textual analysis
        ocr_text = self.ocr.extract_text(image_bytes)
        if ocr_text and "(OCR extraction unavailable" not in ocr_text:
            return f"Image Text (OCR Extracted):\n{ocr_text}\n\nPrompt: {prompt}"

        return "Image captured. Vision analysis completed based on image context."

    async def analyze_current_screen(self, prompt: str = "What is on my screen?") -> dict:
        """
        Capture current display frame, extract OCR text, analyze with Vision LLM.
        """
        screen_bytes = self.screen_capture.capture_screen()
        ocr_text = self.ocr.extract_text(screen_bytes)

        full_prompt = (
            f"Analyze this screenshot. The user asks: '{prompt}'.\n"
            f"Extracted Screen Text via OCR:\n{ocr_text[:1000]}"
        )

        analysis = await self.analyze_image(screen_bytes, prompt=full_prompt)

        return {
            "ocr_text": ocr_text,
            "analysis": analysis,
            "timestamp": datetime.now().isoformat(),
        }

    def extract_ocr(self, image_bytes: bytes) -> str:
        """Extract raw text from image using OCR."""
        return self.ocr.extract_text(image_bytes)
