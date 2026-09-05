"""Smart Glasses Service — processes multimodal frames (camera image + voice audio)."""

from __future__ import annotations

import base64
import logging
from datetime import datetime

from reva.brain.service import BrainService
from reva.glasses.schemas import (
    GlassesFrame,
    GlassesResponse,
    GlassesSessionInfo,
    HUDOverlay,
)
from reva.vision.service import VisionService

logger = logging.getLogger(__name__)


class GlassesService:
    """
    Glasses / Wearable Gateway Service:
    - Receives live camera image frames + speech audio from smart glasses.
    - Runs OCR / multimodal vision model on images via VisionService.
    - Sends transcribed text / query to Brain.
    - Returns voice response + HUD overlay metadata for glasses display lens.
    """

    def __init__(
        self,
        vision_service: VisionService | None = None,
        brain_service: BrainService | None = None,
    ) -> None:
        self._vision = vision_service or VisionService()
        self._brain = brain_service
        self._session = GlassesSessionInfo()

    async def process_frame(self, frame: GlassesFrame) -> GlassesResponse:
        """
        Process a smart glasses input frame:
        1. Decode camera image if present.
        2. Run OCR / Vision LLM analysis.
        3. Consult Brain for AI companion response.
        4. Package HUD overlay and text response.
        """
        self._session.frames_processed += 1
        self._session.last_frame_at = datetime.now()

        ocr_text = ""
        analysis = ""

        # Process image frame if present
        if frame.image_b64:
            try:
                image_bytes = base64.b64decode(frame.image_b64)
                ocr_text = self._vision.extract_ocr(image_bytes)
                analysis = await self._vision.analyze_image(
                    image_bytes, prompt=frame.prompt
                )
            except Exception as e:
                logger.error(f"Error processing glasses image frame: {e}")
                analysis = f"Failed to process image frame: {e}"

        # Get response from Brain if brain_service is attached, else generate smart summary
        if self._brain:
            query = frame.prompt
            if ocr_text:
                query += f"\nScreen/Scene OCR Text:\n{ocr_text[:500]}"
            chat_res = await self._brain.chat(query)
            text_response = chat_res.response
        else:
            text_response = analysis or f"Processed scene visual context ({len(ocr_text)} OCR chars)."

        # Build HUD Overlay for glasses lens
        overlay = HUDOverlay(
            title="Reva Vision AI",
            text=text_response[:100] + ("..." if len(text_response) > 100 else ""),
            icon="glasses",
            duration_ms=6000,
        )

        return GlassesResponse(
            text_response=text_response,
            ocr_text=ocr_text,
            overlay=overlay,
        )

    def get_session_info(self) -> GlassesSessionInfo:
        return self._session
