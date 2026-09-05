"""Health Service — personal health & wellness tracker with dashboards."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta

import aiosqlite

from reva.config import settings
from reva.health.models import HEALTH_INDEXES, HEALTH_TABLES
from reva.health.schemas import (
    GoalPeriod,
    HealthDashboard,
    HealthGoal,
    HealthLog,
    HealthMetricType,
    LogHealthRequest,
    MetricSummary,
    METRIC_UNITS,
    SetHealthGoalRequest,
)

logger = logging.getLogger(__name__)


class HealthService:
    """
    System 11: Health System

    - Log health metrics (water, sleep, calories, exercise, weight, mood).
    - Set daily/weekly health goals.
    - Generate dashboards with aggregated stats, goal progress, and trend analysis.
    """

    def __init__(self, db_path: str | None = None) -> None:
        self._db_path = db_path or settings.sqlite_path
        self._db: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        """Initialize SQLite database and create tables."""
        from pathlib import Path
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(self._db_path)
        self._db.row_factory = aiosqlite.Row

        for sql in HEALTH_TABLES.values():
            await self._db.execute(sql)
        for sql in HEALTH_INDEXES:
            await self._db.execute(sql)

        await self._db.commit()
        logger.info("Health System SQLite database initialized")

    async def close(self) -> None:
        """Close DB connection."""
        if self._db:
            await self._db.close()
            self._db = None

    # ── Metric Logging ───────────────────────────────

    async def log_metric(self, req: LogHealthRequest) -> HealthLog:
        """Log a single health data point."""
        if not self._db:
            await self.initialize()

        log_id = str(uuid.uuid4())
        now_str = datetime.now().isoformat()
        unit = req.unit or METRIC_UNITS.get(req.metric_type.value, "unit")

        await self._db.execute(
            "INSERT INTO health_logs (id, metric_type, value, unit, notes, logged_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (log_id, req.metric_type.value, req.value, unit, req.notes, now_str),
        )
        await self._db.commit()

        return HealthLog(
            id=log_id,
            metric_type=req.metric_type,
            value=req.value,
            unit=unit,
            notes=req.notes,
            logged_at=datetime.fromisoformat(now_str),
        )

    async def get_logs(
        self,
        metric_type: HealthMetricType | None = None,
        days: int = 7,
    ) -> list[HealthLog]:
        """Retrieve health logs, optionally filtered by type and date range."""
        if not self._db:
            await self.initialize()

        cutoff = (datetime.now() - timedelta(days=days)).isoformat()

        if metric_type:
            cursor = await self._db.execute(
                "SELECT * FROM health_logs WHERE metric_type = ? AND logged_at >= ? ORDER BY logged_at DESC",
                (metric_type.value, cutoff),
            )
        else:
            cursor = await self._db.execute(
                "SELECT * FROM health_logs WHERE logged_at >= ? ORDER BY logged_at DESC",
                (cutoff,),
            )

        rows = await cursor.fetchall()
        return [
            HealthLog(
                id=r["id"],
                metric_type=HealthMetricType(r["metric_type"]),
                value=r["value"],
                unit=r["unit"],
                notes=r["notes"],
                logged_at=datetime.fromisoformat(r["logged_at"]),
            )
            for r in rows
        ]

    # ── Goal Management ──────────────────────────────

    async def set_goal(self, req: SetHealthGoalRequest) -> HealthGoal:
        """Set a daily or weekly health goal for a metric type."""
        if not self._db:
            await self.initialize()

        goal_id = str(uuid.uuid4())
        now_str = datetime.now().isoformat()
        unit = req.unit or METRIC_UNITS.get(req.metric_type.value, "unit")

        # Deactivate any existing active goal for the same metric+period
        await self._db.execute(
            "UPDATE health_goals SET is_active = 0 WHERE metric_type = ? AND period = ? AND is_active = 1",
            (req.metric_type.value, req.period.value),
        )

        await self._db.execute(
            "INSERT INTO health_goals (id, metric_type, target_value, unit, period, is_active, created_at) "
            "VALUES (?, ?, ?, ?, ?, 1, ?)",
            (goal_id, req.metric_type.value, req.target_value, unit, req.period.value, now_str),
        )
        await self._db.commit()

        return HealthGoal(
            id=goal_id,
            metric_type=req.metric_type,
            target_value=req.target_value,
            unit=unit,
            period=req.period,
            is_active=True,
            created_at=datetime.fromisoformat(now_str),
        )

    async def get_goals(self) -> list[HealthGoal]:
        """List all active health goals."""
        if not self._db:
            await self.initialize()

        cursor = await self._db.execute(
            "SELECT * FROM health_goals WHERE is_active = 1 ORDER BY created_at DESC"
        )
        rows = await cursor.fetchall()

        return [
            HealthGoal(
                id=r["id"],
                metric_type=HealthMetricType(r["metric_type"]),
                target_value=r["target_value"],
                unit=r["unit"],
                period=GoalPeriod(r["period"]),
                is_active=bool(r["is_active"]),
                created_at=datetime.fromisoformat(r["created_at"]),
            )
            for r in rows
        ]

    # ── Dashboard ────────────────────────────────────

    async def get_dashboard(self, days: int = 7) -> HealthDashboard:
        """Build aggregated health dashboard with stats, goal progress, and trends."""
        if not self._db:
            await self.initialize()

        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        midpoint = (datetime.now() - timedelta(days=days // 2)).isoformat()

        # Get all logs in period
        cursor = await self._db.execute(
            "SELECT * FROM health_logs WHERE logged_at >= ? ORDER BY logged_at",
            (cutoff,),
        )
        all_logs = await cursor.fetchall()

        # Get active goals
        goals = await self.get_goals()
        goal_map = {g.metric_type.value: g for g in goals}

        # Aggregate per metric type
        metric_data: dict[str, list[dict]] = {}
        for row in all_logs:
            mt = row["metric_type"]
            if mt not in metric_data:
                metric_data[mt] = []
            metric_data[mt].append({
                "value": row["value"],
                "unit": row["unit"],
                "logged_at": row["logged_at"],
            })

        summaries: list[MetricSummary] = []

        for mt_value, entries in metric_data.items():
            total = sum(e["value"] for e in entries)
            count = len(entries)
            average = total / count if count > 0 else 0.0
            unit = entries[0]["unit"] if entries else ""

            # Trend: compare first half vs second half averages
            first_half = [e["value"] for e in entries if e["logged_at"] < midpoint]
            second_half = [e["value"] for e in entries if e["logged_at"] >= midpoint]

            trend = "stable"
            if first_half and second_half:
                avg_first = sum(first_half) / len(first_half)
                avg_second = sum(second_half) / len(second_half)
                if avg_second > avg_first * 1.1:
                    trend = "up"
                elif avg_second < avg_first * 0.9:
                    trend = "down"

            # Goal progress
            goal = goal_map.get(mt_value)
            goal_target = goal.target_value if goal else None
            goal_progress = None
            if goal and goal.target_value > 0:
                if goal.period == GoalPeriod.DAILY:
                    # Average daily intake vs daily target
                    goal_progress = min((average / goal.target_value) * 100, 100.0)
                else:
                    # Total vs weekly target
                    goal_progress = min((total / goal.target_value) * 100, 100.0)

            try:
                metric_type_enum = HealthMetricType(mt_value)
            except ValueError:
                continue

            summaries.append(MetricSummary(
                metric_type=metric_type_enum,
                total=round(total, 1),
                average=round(average, 1),
                count=count,
                unit=unit,
                goal_target=goal_target,
                goal_progress_pct=round(goal_progress, 1) if goal_progress is not None else None,
                trend=trend,
            ))

        return HealthDashboard(
            period_days=days,
            metrics=summaries,
            total_logs=len(all_logs),
        )
