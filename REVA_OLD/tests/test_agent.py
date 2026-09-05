"""Tests for Proactive Agent Loop."""

from __future__ import annotations

import pytest
import pytest_asyncio

from reva.agent.schemas import AgentStatus, RoutineResult, RoutineType
from reva.agent.service import ProactiveAgent


@pytest_asyncio.fixture
async def agent_service():
    """Create ProactiveAgent instance for testing."""
    agent = ProactiveAgent()
    yield agent
    await agent.stop()


class TestProactiveAgent:
    """Test scheduler initialization, routine execution, and status."""

    async def test_initial_status(self, agent_service):
        status = agent_service.get_status()
        assert status.running is False
        assert len(status.routines) >= 4

    async def test_run_routine_manual(self, agent_service):
        res = await agent_service.run_routine("learning_insight")
        assert res.routine_name == "learning_insight"
        assert res.status == "success"

        status = agent_service.get_status()
        assert status.total_runs == 1

    async def test_run_nonexistent_routine(self, agent_service):
        res = await agent_service.run_routine("nonexistent")
        assert res.status == "error"
        assert "not found" in res.message

    async def test_start_stop(self, agent_service):
        agent_service.start()
        status = agent_service.get_status()
        assert status.running is True
        assert status.active_routines_count >= 4

        await agent_service.stop()
        status_stopped = agent_service.get_status()
        assert status_stopped.running is False
