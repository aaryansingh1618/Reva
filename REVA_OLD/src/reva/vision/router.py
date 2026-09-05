"""Vision Engine REST API endpoints."""

from __future__ import annotations

import base64
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel

from reva.vision.schemas import AnalyzeImageRequest, OCRResponse, ScreenAnalysisResponse
from reva.vision.service import VisionService

router = APIRouter()

_vision_service: VisionService | None = None


def get_vision_service() -> VisionService:
    global _vision_service
    if _vision_service is None:
        _vision_service = VisionService()
    return _vision_service


class ScreenRequest(BaseModel):
    prompt: str = "What error or content is on my screen?"


@router.post("/analyze")
async def analyze_image(
    prompt: str = "Describe what you see in this image.",
    file: UploadFile = File(...),
    vision: VisionService = Depends(get_vision_service),
):
    """Upload an image and analyze it with Vision LLM."""
    try:
        img_bytes = await file.read()
        analysis = await vision.analyze_image(img_bytes, prompt=prompt)
        return {"analysis": analysis}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Image analysis failed: {e}")


@router.post("/ocr", response_model=OCRResponse)
async def extract_ocr_text(
    file: UploadFile = File(...),
    vision: VisionService = Depends(get_vision_service),
):
    """Upload an image and extract text via OCR."""
    try:
        img_bytes = await file.read()
        extracted = vision.extract_ocr(img_bytes)
        return OCRResponse(extracted_text=extracted)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR extraction failed: {e}")


@router.post("/screen", response_model=ScreenAnalysisResponse)
async def analyze_screen(
    request: ScreenRequest,
    vision: VisionService = Depends(get_vision_service),
):
    """Capture current screen and analyze it with Vision LLM + OCR."""
    try:
        return await vision.analyze_current_screen(prompt=request.prompt)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Screen analysis failed: {e}")
