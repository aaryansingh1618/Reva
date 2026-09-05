"""Proactive Agent Service — in-process background scheduler for autonomous AI routines."""

from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable
from datetime import datetime

from reva.agent.routines import (
    daily_review_routine,
    goal_nudge_routine,
    health_reminder_routine,
    learning_insight_routine,
)
from reva.agent.schemas import AgentStatus, Routine, RoutineResult, RoutineType

logger = logging.getLogger(__name__)

RoutineFunc = Callable[[], Awaitable[RoutineResult]]


class ProactiveAgent:
    """
    Background scheduler for autonomous proactive routines.
    """

    def __init__(self) -> None:
        self._routines: dict[str, Routine] = {}
        self._routine_funcs: dict[str, RoutineFunc] = {}
        self._tasks: dict[str, asyncio.Task] = {}
        self._running = False
        self._total_runs = 0
        self._last_activity: datetime | None = None

        # Register default routines
        self.register_routine("daily_review", daily_review_routine, interval_seconds=86400, rtype=RoutineType.DAILY_REVIEW)
        self.register_routine("health_reminder", health_reminder_routine, interval_seconds=14400, rtype=RoutineType.HEALTH_REMINDER)
        self.register_routine("goal_nudge", goal_nudge_routine, interval_seconds=7200, rtype=RoutineType.GOAL_NUDGE)
        self.register_routine("learning_insight", learning_insight_routine, interval_seconds=10800, rtype=RoutineType.LEARNING_INSIGHT)

    def register_routine(
        self,
        name: str,
        func: RoutineFunc,
        interval_seconds: int = 3600,
        rtype: RoutineType = RoutineType.CUSTOM,
    ) -> None:
        """Register a new proactive routine."""
        self._routines[name] = Routine(
            name=name,
            routine_type=rtype,
            interval_seconds=interval_seconds,
            enabled=True,
        )
        self._routine_funcs[name] = func

    def start(self) -> None:
        """Start the background scheduler for all enabled routines."""
        if self._running:
            return
        self._running = True
        logger.info("Starting Proactive Agent scheduler...")

        for name, routine in self._routines.items():
            if routine.enabled and name not in self._tasks:
                task = asyncio.create_task(self._routine_loop(name))
                self._tasks[name] = task

    async def stop(self) -> None:
        """Stop all background routine tasks."""
        if not self._running:
            return
        self._running = False
        logger.info("Stopping Proactive Agent scheduler...")

        for name, task in self._tasks.items():
            task.cancel()
        
        await asyncio.gather(*self._tasks.values(), return_exceptions=True)
        self._tasks.clear()

    async def _routine_loop(self, name: str) -> None:
        """Background loop for a specific routine."""
        routine = self._routines.get(name)
        if not routine:
            return

        while self._running and routine.enabled:
            try:
                await asyncio.sleep(routine.interval_seconds)
                if not self._running:
                    break
                await self.run_routine(name)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in routine loop '{name}': {e}")
                await asyncio.sleep(60)

    async def run_routine(self, name: str) -> RoutineResult:
        """Manually execute a registered routine immediately."""
        func = self._routine_funcs.get(name)
        routine = self._routines.get(name)

        if not func or not routine:
            return RoutineResult(
                routine_name=name,
                status="error",
                message=f"Routine '{name}' not found.",
            )

        logger.info(f"Executing proactive routine '{name}'...")
        res = await func()

        now = datetime.now()
        routine.last_run = now
        routine.run_count += 1
        self._total_runs += 1
        self._last_activity = now

        return res

    def get_status(self) -> AgentStatus:
        """Return the status of the proactive agent and routines."""
        return AgentStatus(
            running=self._running,
            active_routines_count=len(self._tasks),
            total_runs=self._total_runs,
            last_activity=self._last_activity,
            routines=list(self._routines.values()),
        )
