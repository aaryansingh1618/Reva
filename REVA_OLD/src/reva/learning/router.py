"""Learning Engine API — endpoints for insights, patterns, and preferences."""

from __future__ import annotations

from fastapi import APIRouter

from reva.learning.schemas import (
    LogInteractionRequest,
    PatternType,
    PreferenceCategory,
    SetPreferenceRequest,
)
from reva.learning.service import LearningService

router = APIRouter()


@router.get("/insights")
async def get_insights():
    """Get high-level insights about what Reva has learned about the user."""
    svc = LearningService()
    await svc.initialize()
    try:
        insights = await svc.get_insights()
        return {"insights": [i.model_dump() for i in insights]}
    finally:
        await svc.close()


@router.get("/patterns")
async def get_patterns(pattern_type: PatternType | None = None):
    """Get detected behavioral patterns, optionally filtered by type."""
    svc = LearningService()
    await svc.initialize()
    try:
        patterns = await svc.get_patterns(pattern_type)
        return {"patterns": [p.model_dump() for p in patterns]}
    finally:
        await svc.close()


@router.get("/preferences")
async def get_preferences(category: PreferenceCategory | None = None):
    """Get stored user preferences, optionally filtered by category."""
    svc = LearningService()
    await svc.initialize()
    try:
        prefs = await svc.get_preferences(category)
        return {"preferences": [p.model_dump() for p in prefs]}
    finally:
        await svc.close()


@router.post("/preferences")
async def set_preference(req: SetPreferenceRequest):
    """Set or update a user preference."""
    svc = LearningService()
    await svc.initialize()
    try:
        pref = await svc.set_preference(req)
        return pref.model_dump()
    finally:
        await svc.close()


@router.post("/log")
async def log_interaction(req: LogInteractionRequest):
    """Log a user interaction for pattern analysis."""
    svc = LearningService()
    await svc.initialize()
    try:
        log = await svc.log_interaction(req)
        return log.model_dump()
    finally:
        await svc.close()
