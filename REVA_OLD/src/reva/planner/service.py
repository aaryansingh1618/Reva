"""Task Planner Service — decomposes goals into actionable steps and tracks progress."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime

import aiosqlite

from reva.config import settings
from reva.planner.models import PLANNER_INDEXES, PLANNER_TABLES
from reva.planner.schemas import (
    DailyReview,
    Plan,
    PlanStatus,
    PlanStep,
    StepStatus,
)

logger = logging.getLogger(__name__)


class PlannerService:
    """
    Planner Engine:
    - Breaks high-level user goals into concrete, structured action steps.
    - Manages SQLite persistence for plans and steps.
    - Generates proactive daily progress reviews and self-reflections.
    """

    def __init__(self, db_path: str | None = None) -> None:
        self._db_path = db_path or settings.sqlite_path
        self._db: aiosqlite.Connection | None = None

    async def initialize(self) -> None:
        """Initialize database connection and tables."""
        from pathlib import Path
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(self._db_path)
        self._db.row_factory = aiosqlite.Row

        for sql in PLANNER_TABLES.values():
            await self._db.execute(sql)
        for sql in PLANNER_INDEXES:
            await self._db.execute(sql)

        await self._db.commit()

    async def close(self) -> None:
        """Close DB connection."""
        if self._db:
            await self._db.close()
            self._db = None

    async def create_plan(
        self,
        goal: str,
        timeframe: str = "flexible",
        brain_service=None,
    ) -> Plan:
        """
        Decompose a user goal into structured steps using LLM or smart fallback parser.
        """
        if not self._db:
            await self.initialize()

        plan_id = str(uuid.uuid4())
        now_str = datetime.now().isoformat()

        # Step breakdown generation via LLM or structured rules
        step_items = await self._generate_steps_for_goal(goal, timeframe, brain_service)

        # Insert Plan record
        await self._db.execute(
            "INSERT INTO plans (id, goal, timeframe, status, progress, created_at, updated_at) "
            "VALUES (?, ?, ?, 'active', 0.0, ?, ?)",
            (plan_id, goal, timeframe, now_str, now_str),
        )

        steps: list[PlanStep] = []
        for idx, item in enumerate(step_items):
            step_id = str(uuid.uuid4())
            title = item.get("title", f"Step {idx + 1}")
            desc = item.get("description", "")
            cat = item.get("category", "general")
            due = item.get("due_date", None)

            await self._db.execute(
                "INSERT INTO plan_steps (id, plan_id, title, description, category, status, order_index, due_date, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, 'pending', ?, ?, ?, ?)",
                (step_id, plan_id, title, desc, cat, idx, due, now_str, now_str),
            )

            steps.append(
                PlanStep(
                    id=step_id,
                    plan_id=plan_id,
                    title=title,
                    description=desc,
                    category=cat,
                    status=StepStatus.PENDING,
                    order_index=idx,
                    due_date=due,
                    created_at=datetime.fromisoformat(now_str),
                    updated_at=datetime.fromisoformat(now_str),
                )
            )

        await self._db.commit()

        return Plan(
            id=plan_id,
            goal=goal,
            timeframe=timeframe,
            status=PlanStatus.ACTIVE,
            progress=0.0,
            steps=steps,
            created_at=datetime.fromisoformat(now_str),
            updated_at=datetime.fromisoformat(now_str),
        )

    async def get_plan(self, plan_id: str) -> Plan | None:
        """Retrieve a plan and its steps by ID."""
        if not self._db:
            await self.initialize()

        cursor = await self._db.execute("SELECT * FROM plans WHERE id = ?", (plan_id,))
        row = await cursor.fetchone()
        if not row:
            return None

        steps_cursor = await self._db.execute(
            "SELECT * FROM plan_steps WHERE plan_id = ? ORDER BY order_index ASC",
            (plan_id,),
        )
        step_rows = await steps_cursor.fetchall()

        steps = [
            PlanStep(
                id=s["id"],
                plan_id=s["plan_id"],
                title=s["title"],
                description=s["description"],
                category=s["category"],
                status=StepStatus(s["status"]),
                order_index=s["order_index"],
                due_date=s["due_date"],
                created_at=datetime.fromisoformat(s["created_at"]),
                updated_at=datetime.fromisoformat(s["updated_at"]),
            )
            for s in step_rows
        ]

        return Plan(
            id=row["id"],
            goal=row["goal"],
            timeframe=row["timeframe"],
            status=PlanStatus(row["status"]),
            progress=row["progress"],
            steps=steps,
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    async def get_active_plans(self) -> list[Plan]:
        """List all active plans."""
        if not self._db:
            await self.initialize()

        cursor = await self._db.execute("SELECT id FROM plans WHERE status = 'active'")
        rows = await cursor.fetchall()

        plans = []
        for r in rows:
            p = await self.get_plan(r["id"])
            if p:
                plans.append(p)
        return plans

    async def update_step_status(
        self, plan_id: str, step_id: str, new_status: StepStatus
    ) -> Plan | None:
        """Update step status and recalculate plan overall progress."""
        if not self._db:
            await self.initialize()

        now_str = datetime.now().isoformat()
        await self._db.execute(
            "UPDATE plan_steps SET status = ?, updated_at = ? WHERE id = ? AND plan_id = ?",
            (new_status.value, now_str, step_id, plan_id),
        )

        # Recalculate progress
        cursor = await self._db.execute(
            "SELECT status FROM plan_steps WHERE plan_id = ?", (plan_id,)
        )
        rows = await cursor.fetchall()
        if rows:
            completed_cnt = sum(1 for r in rows if r["status"] == StepStatus.COMPLETED.value)
            progress = (completed_cnt / len(rows)) * 100.0
            plan_status = "completed" if progress >= 100.0 else "active"

            await self._db.execute(
                "UPDATE plans SET progress = ?, status = ?, updated_at = ? WHERE id = ?",
                (progress, plan_status, now_str, plan_id),
            )

        await self._db.commit()
        return await self.get_plan(plan_id)

    async def generate_daily_review(self) -> DailyReview:
        """Proactive nightly reflection summarizing plan completion and next actions."""
        plans = await self.get_active_plans()
        total_plans = len(plans)
        completed_steps_today = 0
        pending_steps = 0

        for p in plans:
            for s in p.steps:
                if s.status == StepStatus.COMPLETED:
                    completed_steps_today += 1
                elif s.status in (StepStatus.PENDING, StepStatus.IN_PROGRESS):
                    pending_steps += 1

        reflection = (
            f"Daily Review ({datetime.now().strftime('%Y-%m-%d')}): You have {total_plans} active plan(s). "
            f"Currently {completed_steps_today} step(s) completed, with {pending_steps} step(s) remaining."
        )

        suggested = []
        for p in plans:
            for s in p.steps:
                if s.status == StepStatus.PENDING:
                    suggested.append(f"Focus on plan '{p.goal}': {s.title}")
                    break

        return DailyReview(
            date=datetime.now().strftime("%Y-%m-%d"),
            total_plans=total_plans,
            completed_steps_today=completed_steps_today,
            pending_steps=pending_steps,
            reflection=reflection,
            suggested_actions=suggested[:3] or ["Set a new goal for tomorrow!"],
        )

    async def _generate_steps_for_goal(
        self, goal: str, timeframe: str, brain_service
    ) -> list[dict]:
        """Generate structured steps using LLM or heuristic breakdown."""
        if brain_service:
            try:
                prompt = (
                    f"Decompose the following user goal into 4-6 clear, actionable steps for a {timeframe} timeframe.\n"
                    f"Goal: '{goal}'\n"
                    "Return ONLY valid JSON format as a list of objects with keys: 'title', 'description', 'category'.\n"
                    "Example: [{\"title\": \"Step 1\", \"description\": \"...\", \"category\": \"workout\"}]"
                )
                res = await brain_service.chat(prompt)
                # Parse JSON array from LLM response
                text = res.response.strip()
                if "```json" in text:
                    text = text.split("```json")[1].split("```")[0].strip()
                elif "```" in text:
                    text = text.split("```")[1].split("```")[0].strip()
                
                parsed = json.loads(text)
                if isinstance(parsed, list) and len(parsed) > 0:
                    return parsed
            except Exception as e:
                logger.warning(f"LLM goal breakdown failed, falling back to rule engine: {e}")

        # Fallback rule-based step generator
        return [
            {
                "title": "Define requirements & scope",
                "description": f"Clarify targets and milestones for '{goal}'.",
                "category": "planning",
            },
            {
                "title": "Initial Setup & Preparation",
                "description": "Gather necessary tools, materials, and routines.",
                "category": "setup",
            },
            {
                "title": "Execution Phase 1",
                "description": "Execute primary core tasks.",
                "category": "action",
            },
            {
                "title": "Review & Milestone Check",
                "description": "Assess progress and adjust plan as needed.",
                "category": "review",
            },
        ]
