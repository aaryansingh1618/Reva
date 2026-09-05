"""Pydantic schemas for the Personality Engine."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel


class PersonalityMode(str, Enum):
    """Available personality modes."""

    FRIEND = "friend"
    TEACHER = "teacher"
    RESEARCHER = "researcher"
    COACH = "coach"
    PROGRAMMER = "programmer"
    BUSINESS_ADVISOR = "business_advisor"
    PROFESSIONAL = "professional"


class ModeInfo(BaseModel):
    """Detailed information about a personality mode."""

    name: str
    display_name: str
    description: str
    emoji: str
    is_active: bool = False


class SwitchModeRequest(BaseModel):
    """Request to switch personality mode."""

    mode: PersonalityMode


class SwitchModeResponse(BaseModel):
    """Response after switching mode."""

    previous_mode: str
    current_mode: str
    message: str
