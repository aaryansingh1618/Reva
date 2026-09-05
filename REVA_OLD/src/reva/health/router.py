"""Health System API — endpoints for health tracking, goals, and dashboards."""

from __future__ import annotations

from fastapi import APIRouter

from reva.health.schemas import (
    HealthMetricType,
    LogHealthRequest,
    SetHealthGoalRequest,
)
from reva.health.service import HealthService

router = APIRouter()


@router.get("/dashboard")
async def health_dashboard(days: int = 7):
    """Get aggregated health dashboard with stats, goal progress, and trends."""
    svc = HealthService()
    await svc.initialize()
    try:
        dashboard = await svc.get_dashboard(days=days)
        return dashboard.model_dump()
    finally:
        await svc.close()


@router.post("/log")
async def log_health_metric(req: LogHealthRequest):
    """Log a health metric data point."""
    svc = HealthService()
    await svc.initialize()
    try:
        log = await svc.log_metric(req)
        return log.model_dump()
    finally:
        await svc.close()


@router.get("/logs")
async def get_health_logs(
    metric_type: HealthMetricType | None = None,
    days: int = 7,
):
    """View logged health data with optional filters."""
    svc = HealthService()
    await svc.initialize()
    try:
        logs = await svc.get_logs(metric_type=metric_type, days=days)
        return {"logs": [l.model_dump() for l in logs]}
    finally:
        await svc.close()


@router.post("/goals")
async def set_health_goal(req: SetHealthGoalRequest):
    """Set a daily or weekly health goal."""
    svc = HealthService()
    await svc.initialize()
    try:
        goal = await svc.set_goal(req)
        return goal.model_dump()
    finally:
        await svc.close()


@router.get("/goals")
async def get_health_goals():
    """List all active health goals."""
    svc = HealthService()
    await svc.initialize()
    try:
        goals = await svc.get_goals()
        return {"goals": [g.model_dump() for g in goals]}
    finally:
        await svc.close()
