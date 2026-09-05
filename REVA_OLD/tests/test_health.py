"""Tests for System 11: Health System."""

from __future__ import annotations

import pytest
import pytest_asyncio

from reva.health.schemas import (
    GoalPeriod,
    HealthMetricType,
    LogHealthRequest,
    SetHealthGoalRequest,
)
from reva.health.service import HealthService


@pytest_asyncio.fixture
async def health_service(tmp_path):
    """Create a HealthService with temporary storage."""
    svc = HealthService(db_path=str(tmp_path / "test_health.db"))
    await svc.initialize()
    yield svc
    await svc.close()


class TestMetricLogging:
    """Tests for health metric logging."""

    async def test_log_water(self, health_service):
        log = await health_service.log_metric(
            LogHealthRequest(metric_type=HealthMetricType.WATER, value=500)
        )
        assert log.value == 500.0
        assert log.unit == "ml"
        assert log.metric_type == HealthMetricType.WATER

    async def test_log_sleep(self, health_service):
        log = await health_service.log_metric(
            LogHealthRequest(metric_type=HealthMetricType.SLEEP, value=7.5)
        )
        assert log.value == 7.5
        assert log.unit == "hours"

    async def test_log_with_custom_unit(self, health_service):
        log = await health_service.log_metric(
            LogHealthRequest(metric_type=HealthMetricType.WEIGHT, value=75, unit="lbs")
        )
        assert log.unit == "lbs"

    async def test_log_with_notes(self, health_service):
        log = await health_service.log_metric(
            LogHealthRequest(
                metric_type=HealthMetricType.EXERCISE,
                value=30,
                notes="Morning run",
            )
        )
        assert log.notes == "Morning run"

    async def test_get_logs_filtered(self, health_service):
        await health_service.log_metric(
            LogHealthRequest(metric_type=HealthMetricType.WATER, value=300)
        )
        await health_service.log_metric(
            LogHealthRequest(metric_type=HealthMetricType.SLEEP, value=8)
        )

        water_logs = await health_service.get_logs(metric_type=HealthMetricType.WATER)
        assert len(water_logs) == 1
        assert water_logs[0].metric_type == HealthMetricType.WATER

    async def test_get_all_logs(self, health_service):
        await health_service.log_metric(
            LogHealthRequest(metric_type=HealthMetricType.WATER, value=500)
        )
        await health_service.log_metric(
            LogHealthRequest(metric_type=HealthMetricType.SLEEP, value=7)
        )
        await health_service.log_metric(
            LogHealthRequest(metric_type=HealthMetricType.CALORIES, value=2000)
        )

        all_logs = await health_service.get_logs()
        assert len(all_logs) == 3


class TestGoals:
    """Tests for health goal management."""

    async def test_set_goal(self, health_service):
        goal = await health_service.set_goal(
            SetHealthGoalRequest(
                metric_type=HealthMetricType.WATER,
                target_value=2000,
                period=GoalPeriod.DAILY,
            )
        )
        assert goal.target_value == 2000.0
        assert goal.unit == "ml"
        assert goal.is_active is True

    async def test_get_active_goals(self, health_service):
        await health_service.set_goal(
            SetHealthGoalRequest(
                metric_type=HealthMetricType.WATER, target_value=2000,
            )
        )
        await health_service.set_goal(
            SetHealthGoalRequest(
                metric_type=HealthMetricType.SLEEP, target_value=8,
            )
        )

        goals = await health_service.get_goals()
        assert len(goals) == 2

    async def test_replace_existing_goal(self, health_service):
        """Setting a new goal for the same metric+period should deactivate the old one."""
        await health_service.set_goal(
            SetHealthGoalRequest(
                metric_type=HealthMetricType.WATER, target_value=2000,
            )
        )
        await health_service.set_goal(
            SetHealthGoalRequest(
                metric_type=HealthMetricType.WATER, target_value=3000,
            )
        )

        goals = await health_service.get_goals()
        water_goals = [g for g in goals if g.metric_type == HealthMetricType.WATER]
        assert len(water_goals) == 1
        assert water_goals[0].target_value == 3000.0


class TestDashboard:
    """Tests for health dashboard generation."""

    async def test_empty_dashboard(self, health_service):
        dashboard = await health_service.get_dashboard()
        assert dashboard.total_logs == 0
        assert dashboard.metrics == []

    async def test_dashboard_with_data(self, health_service):
        # Log some metrics
        await health_service.log_metric(
            LogHealthRequest(metric_type=HealthMetricType.WATER, value=500)
        )
        await health_service.log_metric(
            LogHealthRequest(metric_type=HealthMetricType.WATER, value=750)
        )
        await health_service.log_metric(
            LogHealthRequest(metric_type=HealthMetricType.SLEEP, value=7)
        )

        dashboard = await health_service.get_dashboard()
        assert dashboard.total_logs == 3
        assert len(dashboard.metrics) == 2  # water and sleep

        water = [m for m in dashboard.metrics if m.metric_type == HealthMetricType.WATER][0]
        assert water.total == 1250.0
        assert water.average == 625.0
        assert water.count == 2

    async def test_dashboard_with_goal_progress(self, health_service):
        # Set a daily water goal
        await health_service.set_goal(
            SetHealthGoalRequest(
                metric_type=HealthMetricType.WATER,
                target_value=2000,
                period=GoalPeriod.DAILY,
            )
        )

        # Log water intake
        await health_service.log_metric(
            LogHealthRequest(metric_type=HealthMetricType.WATER, value=1000)
        )

        dashboard = await health_service.get_dashboard()
        water = [m for m in dashboard.metrics if m.metric_type == HealthMetricType.WATER][0]
        assert water.goal_target == 2000.0
        assert water.goal_progress_pct is not None
        assert water.goal_progress_pct == 50.0  # 1000/2000 * 100
