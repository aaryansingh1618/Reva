"""Pydantic schemas for Smart Glasses / Wearable Gateway."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class GlassesFrame(BaseModel):
    """Input payload from smart glasses or wearable client."""

    image_b64: str | None = None  # Base64 encoded JPEG/PNG frame
    audio_b64: str | None = None  # Base64 encoded WAV audio chunk
    prompt: str = "Analyze visual context and user input"
    device_id: str = "smart_glasses_01"
    timestamp: datetime = Field(default_factory=datetime.now)


class HUDOverlay(BaseModel):
    """Visual overlay / heads-up display data for glasses lens."""

    title: str = ""
    text: str = ""
    icon: str = "info"
    highlight_box: list[int] | None = None  # [x, y, w, h] bounding box if applicable
    duration_ms: int = 5000


class GlassesResponse(BaseModel):
    """Output payload sent back to smart glasses client."""

    text_response: str = ""
    audio_b64: str | None = None  # TTS response audio
    ocr_text: str = ""
    overlay: HUDOverlay | None = None
    processed_at: datetime = Field(default_factory=datetime.now)


class GlassesSessionInfo(BaseModel):
    """Statistics for an active smart glasses streaming session."""

    device_id: str = "smart_glasses_01"
    frames_processed: int = 0
    audio_chunks_processed: int = 0
    connected_at: datetime = Field(default_factory=datetime.now)
    last_frame_at: datetime | None = None
