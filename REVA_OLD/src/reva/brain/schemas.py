"""Pydantic schemas for the Brain (LLM) engine."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    """A single chat message."""

    role: str = Field(..., description="Either 'user' or 'assistant'")
    content: str


class ChatRequest(BaseModel):
    """Request to chat with Reva."""

    message: str
    conversation_id: str | None = None


class ChatResponse(BaseModel):
    """Response from Reva."""

    response: str
    conversation_id: str
    personality_mode: str


class ModelInfo(BaseModel):
    """Information about an available LLM model."""

    name: str
    size: str | None = None
    modified_at: str | None = None
