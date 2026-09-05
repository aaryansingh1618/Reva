"""Pydantic schemas for System 10: Learning Engine."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class PatternType(str, Enum):
    """Types of behavioral patterns Reva can detect."""

    SCHEDULE = "schedule"
    PREFERENCE = "preference"
    HABIT = "habit"
    TOPIC = "topic"


class PreferenceCategory(str, Enum):
    """Categories for user preferences."""

    COMMUNICATION = "communication"
    CODING = "coding"
    TOPICS = "topics"
    WORKFLOW = "workflow"
    GENERAL = "general"


class PreferenceSource(str, Enum):
    """How a preference was determined."""

    EXPLICIT = "explicit"
    INFERRED = "inferred"


class InteractionType(str, Enum):
    """Types of user interactions logged."""

    CHAT = "chat"
    COMMAND = "command"
    TOOL_USE = "tool_use"
    SEARCH = "search"


# ── Response Models ──────────────────────────────────


class UserPattern(BaseModel):
    """A detected behavioral pattern."""

    id: str
    pattern_type: PatternType
    pattern_key: str
    pattern_value: str
    confidence: float = Field(ge=0.0, le=1.0, default=0.5)
    occurrences: int = 1
    first_seen: datetime
    last_seen: datetime


class UserPreference(BaseModel):
    """A stored user preference."""

    id: str
    category: PreferenceCategory
    key: str
    value: str
    source: PreferenceSource = PreferenceSource.EXPLICIT
    created_at: datetime
    updated_at: datetime


class InteractionLog(BaseModel):
    """A logged user interaction."""

    id: str
    interaction_type: InteractionType
    content_summary: str
    metadata_json: str = "{}"
    created_at: datetime


class LearningInsight(BaseModel):
    """A high-level summary of what Reva has learned about the user."""

    category: str
    insight: str
    confidence: float = 0.5
    based_on: int = 0  # number of observations


# ── Request Models ───────────────────────────────────


class LogInteractionRequest(BaseModel):
    """Request to log a user interaction."""

    interaction_type: InteractionType = InteractionType.CHAT
    content_summary: str
    metadata: dict = Field(default_factory=dict)


class SetPreferenceRequest(BaseModel):
    """Request to set a user preference."""

    category: PreferenceCategory = PreferenceCategory.GENERAL
    key: str
    value: str
    source: PreferenceSource = PreferenceSource.EXPLICIT
