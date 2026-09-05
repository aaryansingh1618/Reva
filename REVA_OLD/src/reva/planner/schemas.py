"""Pydantic schemas for the Task Planner Engine."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class StepStatus(str, Enum):
    """Status of an individual plan step."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"


class PlanStatus(str, Enum):
    """Status of an overall plan."""

    ACTIVE = "active"
    COMPLETED = "completed"
    PAUSED = "paused"
    CANCELLED = "cancelled"


class PlanStep(BaseModel):
    """A single actionable step within a plan."""

    id: str
    plan_id: str
    title: str
    description: str | None = None
    category: str = "general"
    status: StepStatus = StepStatus.PENDING
    order_index: int = 0
    due_date: str | None = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class Plan(BaseModel):
    """A complete plan generated from a goal."""

    id: str
    goal: str
    timeframe: str = "flexible"
    status: PlanStatus = PlanStatus.ACTIVE
    progress: float = 0.0  # Percentage 0.0 to 100.0
    steps: list[PlanStep] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class CreatePlanRequest(BaseModel):
    """Request to generate a new plan from a goal."""

    goal: str
    timeframe: str = "flexible"


class UpdateStepRequest(BaseModel):
    """Request to update a plan step status."""

    status: StepStatus


class DailyReview(BaseModel):
    """Nightly self-reflection and proactive progress summary."""

    date: str
    total_plans: int
    completed_steps_today: int
    pending_steps: int
    reflection: str
    suggested_actions: list[str]
