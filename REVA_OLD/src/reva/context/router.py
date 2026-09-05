"""Context Orchestrator API router."""

from __future__ import annotations

from fastapi import APIRouter

from reva.context.schemas import UnifiedContext
from reva.context.service import ContextOrchestrator

router = APIRouter()


@router.get("/current", response_model=UnifiedContext)
async def get_current_context(query: str = ""):
    """Fetch real-time unified context snapshot aggregated across all 12 systems."""
    orchestrator = ContextOrchestrator()
    return await orchestrator.build_context(user_query=query)
