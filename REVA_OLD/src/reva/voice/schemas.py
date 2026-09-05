"""Pydantic schemas for the Voice Engine."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class AudioFormat(str, Enum):
    """Supported audio formats."""

    WAV = "wav"
    MP3 = "mp3"
    OGG = "ogg"
    RAW = "raw"


class TranscribeResponse(BaseModel):
    """Response from speech-to-text transcription."""

    text: str
    language: str = "en"
    duration_seconds: float | None = None


class SynthesizeRequest(BaseModel):
    """Request to convert text to speech."""

    text: str
    voice: str | None = None
    speed: float = Field(default=1.0, ge=0.5, le=2.0)


class VoiceStreamMessage(BaseModel):
    """WebSocket message for real-time voice streaming."""

    type: str  # "audio", "text", "control"
    data: str | None = None  # Base64 audio or text content
    control: str | None = None  # "start", "stop", "interrupt"
