"""Tests for Context Orchestrator."""

from __future__ import annotations

import pytest
import pytest_asyncio

from reva.context.schemas import UnifiedContext
from reva.context.service import ContextOrchestrator


@pytest_asyncio.fixture
async def context_orchestrator(memory_service, personality_service):
    """Create ContextOrchestrator instance for testing."""
    return ContextOrchestrator(
        memory_service=memory_service,
        personality_service=personality_service,
    )


class TestContextOrchestrator:
    """Test unified context aggregation across all systems."""

    async def test_build_context(self, context_orchestrator):
        ctx = await context_orchestrator.build_context(user_query="How am I doing today?")
        assert isinstance(ctx, UnifiedContext)
        assert ctx.user_query == "How am I doing today?"
        assert ctx.active_personality_mode == "friend"

    async def test_format_for_brain(self, context_orchestrator):
        ctx = await context_orchestrator.build_context()
        formatted = context_orchestrator.format_for_brain(ctx)
        assert isinstance(formatted, str)
