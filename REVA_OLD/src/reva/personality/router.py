"""Personality Engine REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from reva.dependencies import get_personality_service
from reva.personality.schemas import ModeInfo, SwitchModeRequest, SwitchModeResponse
from reva.personality.service import PersonalityService

router = APIRouter()


@router.get("/modes", response_model=list[ModeInfo])
async def list_modes(
    personality: PersonalityService = Depends(get_personality_service),
):
    """List all available personality modes."""
    return personality.list_modes()


@router.get("/current", response_model=ModeInfo)
async def get_current_mode(
    personality: PersonalityService = Depends(get_personality_service),
):
    """Get the currently active personality mode."""
    return personality.get_mode_info()


@router.put("/mode", response_model=SwitchModeResponse)
async def switch_mode(
    request: SwitchModeRequest,
    personality: PersonalityService = Depends(get_personality_service),
):
    """Switch Reva's personality mode."""
    result = personality.switch_mode(request.mode)
    return SwitchModeResponse(**result)
