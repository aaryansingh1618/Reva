"""Pydantic schemas for System 11: Health System."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class HealthMetricType(str, Enum):
    """Types of health metrics that can be tracked."""

    WATER = "water"
    SLEEP = "sleep"
    CALORIES = "calories"
    EXERCISE = "exercise"
    WEIGHT = "weight"
    MOOD = "mood"


class GoalPeriod(str, Enum):
    """Time period for health goals."""

    DAILY = "daily"
    WEEKLY = "weekly"


# ── Default units for each metric type ───────────────

METRIC_UNITS: dict[str, str] = {
    "water": "ml",
    "sleep": "hours",
    "calories": "kcal",
    "exercise": "minutes",
    "weight": "kg",
    "mood": "score",
}


# ── Response Models ──────────────────────────────────


class HealthLog(BaseModel):
    """A single health metric data point."""

    id: str
    metric_type: HealthMetricType
    value: float
    unit: str
    notes: str = ""
    logged_at: datetime


class HealthGoal(BaseModel):
    """A health goal the user is tracking toward."""

    id: str
    metric_type: HealthMetricType
    target_value: float
    unit: str
    period: GoalPeriod = GoalPeriod.DAILY
    is_active: bool = True
    created_at: datetime


class MetricSummary(BaseModel):
    """Aggregated summary for a single metric type over a period."""

    metric_type: HealthMetricType
    total: float = 0.0
    average: float = 0.0
    count: int = 0
    unit: str = ""
    goal_target: float | None = None
    goal_progress_pct: float | None = None
    trend: str = "stable"  # "up", "down", "stable"


class HealthDashboard(BaseModel):
    """Full health dashboard with metric summaries."""

    period_days: int = 7
    metrics: list[MetricSummary] = Field(default_factory=list)
    total_logs: int = 0


# ── Request Models ───────────────────────────────────


class LogHealthRequest(BaseModel):
    """Request to log a health metric."""

    metric_type: HealthMetricType
    value: float
    unit: str | None = None  # Defaults based on metric_type
    notes: str = ""


class SetHealthGoalRequest(BaseModel):
    """Request to set a health goal."""

    metric_type: HealthMetricType
    target_value: float
    unit: str | None = None
    period: GoalPeriod = GoalPeriod.DAILY
