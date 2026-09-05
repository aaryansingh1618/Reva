"""Pydantic schemas for the Memory Engine."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class MemoryType(str, Enum):
    """Categories of memory Reva can store."""

    CONVERSATION = "conversation"  # Chat messages
    FACT = "fact"                  # Learned facts about the user
    GOAL = "goal"                 # User's goals and aspirations
    PREFERENCE = "preference"     # User preferences
    PERSON = "person"             # People the user knows
    EVENT = "event"               # Events and appointments
    HABIT = "habit"               # User's habits and routines
    NOTE = "note"                 # Explicit notes from the user


class Memory(BaseModel):
    """A single memory unit."""

    id: str | None = None
    content: str
    memory_type: MemoryType = MemoryType.FACT
    metadata: dict = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.now)
    importance: float = Field(default=0.5, ge=0.0, le=1.0)

    model_config = ConfigDict(arbitrary_types_allowed=True)


class StoreRequest(BaseModel):
    """Request to store a new memory."""

    content: str
    memory_type: MemoryType = MemoryType.FACT
    metadata: dict = Field(default_factory=dict)
    importance: float = Field(default=0.5, ge=0.0, le=1.0)


class SearchRequest(BaseModel):
    """Request to search memories semantically."""

    query: str
    k: int = Field(default=5, ge=1, le=50)
    memory_type: MemoryType | None = None


class SearchResponse(BaseModel):
    """Response containing search results."""

    query: str
    results: list[Memory]
    total: int


class FactsResponse(BaseModel):
    """Response containing known facts."""

    facts: list[Memory]
    total: int
