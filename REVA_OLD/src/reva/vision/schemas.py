"""Pydantic schemas for System 6: Vision Engine."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AnalyzeImageRequest(BaseModel):
    """Request to analyze an image with a text prompt."""

    prompt: str = Field(default="Describe what you see in this image.")
    image_base64: str | None = None


class ScreenAnalysisResponse(BaseModel):
    """Response from screen capture analysis."""

    ocr_text: str
    analysis: str
    timestamp: str


class OCRResponse(BaseModel):
    """Response from OCR text extraction."""

    extracted_text: str
