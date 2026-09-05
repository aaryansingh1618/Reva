"""Pydantic schemas for Context Orchestrator."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class UnifiedContext(BaseModel):
    """
    Complete unified context snapshot aggregated across all 12 Reva core systems.
    """

    user_query: str = ""
    memory_facts: list[str] = Field(default_factory=list)
    memory_goals: list[str] = Field(default_factory=list)
    active_plans: list[dict[str, Any]] = Field(default_factory=list)
    health_summary: dict[str, Any] = Field(default_factory=dict)
    learning_insights: list[str] = Field(default_factory=list)
    device_status: list[dict[str, Any]] = Field(default_factory=list)
    security_status: dict[str, Any] = Field(default_factory=dict)
    active_personality_mode: str = "friend"
    timestamp: datetime = Field(default_factory=datetime.now)
