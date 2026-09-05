"""Task Planner REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from reva.dependencies import get_brain_service
from reva.planner.schemas import (
    CreatePlanRequest,
    DailyReview,
    Plan,
    UpdateStepRequest,
)
from reva.planner.service import PlannerService

router = APIRouter()

# Singleton service instance for planner router
_planner_service: PlannerService | None = None


async def get_planner_service() -> PlannerService:
    global _planner_service
    if _planner_service is None:
        _planner_service = PlannerService()
        await _planner_service.initialize()
    return _planner_service


@router.post("/create", response_model=Plan)
async def create_plan(
    request: CreatePlanRequest,
    planner: PlannerService = Depends(get_planner_service),
    brain=Depends(get_brain_service),
):
    """Decompose a goal into a structured multi-step plan."""
    return await planner.create_plan(
        goal=request.goal,
        timeframe=request.timeframe,
        brain_service=brain,
    )


@router.get("/active", response_model=list[Plan])
async def get_active_plans(
    planner: PlannerService = Depends(get_planner_service),
):
    """List all active plans."""
    return await planner.get_active_plans()


@router.get("/review", response_model=DailyReview)
async def get_daily_review(
    planner: PlannerService = Depends(get_planner_service),
):
    """Generate daily progress review and self-reflection."""
    return await planner.generate_daily_review()


@router.get("/{plan_id}", response_model=Plan)
async def get_plan(
    plan_id: str,
    planner: PlannerService = Depends(get_planner_service),
):
    """Get details for a specific plan."""
    plan = await planner.get_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    return plan


@router.put("/{plan_id}/steps/{step_id}", response_model=Plan)
async def update_step_status(
    plan_id: str,
    step_id: str,
    request: UpdateStepRequest,
    planner: PlannerService = Depends(get_planner_service),
):
    """Update step status (pending -> completed, etc.) and recalculate plan progress."""
    updated = await planner.update_step_status(
        plan_id=plan_id,
        step_id=step_id,
        new_status=request.status,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Plan or step not found")
    return updated
