"""Tests for System 4: Task Planner Engine."""

from __future__ import annotations

import pytest

from reva.planner.schemas import StepStatus
from reva.planner.service import PlannerService


from pytest_asyncio import fixture as pytest_asyncio_fixture


@pytest_asyncio_fixture
async def planner_service(tmp_path):
    db_path = str(tmp_path / "planner_test.db")
    service = PlannerService(db_path=db_path)
    await service.initialize()
    yield service
    await service.close()


class TestPlannerService:
    @pytest.mark.asyncio
    async def test_create_plan(self, planner_service):
        plan = await planner_service.create_plan(
            goal="Build Reva AI OS",
            timeframe="3 months",
        )
        assert plan.id is not None
        assert plan.goal == "Build Reva AI OS"
        assert len(plan.steps) >= 4
        assert plan.progress == 0.0

    @pytest.mark.asyncio
    async def test_get_plan(self, planner_service):
        created = await planner_service.create_plan(goal="Run 5K marathon")
        fetched = await planner_service.get_plan(created.id)

        assert fetched is not None
        assert fetched.id == created.id
        assert len(fetched.steps) == len(created.steps)

    @pytest.mark.asyncio
    async def test_update_step_status_recalculates_progress(self, planner_service):
        plan = await planner_service.create_plan(goal="Learn Rust")
        first_step = plan.steps[0]

        updated_plan = await planner_service.update_step_status(
            plan_id=plan.id,
            step_id=first_step.id,
            new_status=StepStatus.COMPLETED,
        )

        assert updated_plan is not None
        assert updated_plan.progress > 0.0

    @pytest.mark.asyncio
    async def test_daily_review(self, planner_service):
        await planner_service.create_plan(goal="Exercise daily")
        review = await planner_service.generate_daily_review()

        assert review.total_plans >= 1
        assert len(review.suggested_actions) >= 1
        assert "Daily Review" in review.reflection
