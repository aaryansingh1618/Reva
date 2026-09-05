"""Built-in proactive routine implementations for Reva Agent."""

from __future__ import annotations

import logging
from datetime import datetime

from reva.agent.schemas import ProactiveMessage, RoutineResult
from reva.health.service import HealthService
from reva.learning.service import LearningService
from reva.notifications.service import NotificationService
from reva.planner.service import PlannerService

logger = logging.getLogger(__name__)


async def daily_review_routine() -> RoutineResult:
    """Routine: Generate daily review and dispatch notification."""
    try:
        planner = PlannerService()
        await planner.initialize()
        review = await planner.generate_daily_review()
        await planner.close()

        notifier = NotificationService()
        notifier.send_notification(
            title="🌅 Reva Daily Review",
            message=review.reflection,
            priority="normal",
        )

        return RoutineResult(
            routine_name="daily_review",
            status="success",
            message=f"Generated daily review for {review.date}",
            data={
                "reflection": review.reflection,
                "suggested_actions": review.suggested_actions,
            },
        )
    except Exception as e:
        logger.error(f"Error in daily_review_routine: {e}")
        return RoutineResult(
            routine_name="daily_review",
            status="error",
            message=str(e),
        )


async def health_reminder_routine() -> RoutineResult:
    """Routine: Check health logs and send reminders if needed."""
    try:
        health = HealthService()
        await health.initialize()
        logs = await health.get_logs(days=1)
        await health.close()

        water_logs = [l for l in logs if l.metric_type.value == "water"]
        water_total = sum(l.value for l in water_logs)

        msg = ""
        if water_total < 1000:
            msg = f"Hydration check! You've logged {water_total:.0f}ml water today. Remember to drink water!"

        if msg:
            notifier = NotificationService()
            notifier.send_notification(
                title="💧 Health Reminder",
                message=msg,
                priority="normal",
            )
            return RoutineResult(
                routine_name="health_reminder",
                status="success",
                message=msg,
                data={"water_total_ml": water_total},
            )

        return RoutineResult(
            routine_name="health_reminder",
            status="skipped",
            message="Health metrics look good for today.",
            data={"water_total_ml": water_total},
        )
    except Exception as e:
        logger.error(f"Error in health_reminder_routine: {e}")
        return RoutineResult(
            routine_name="health_reminder",
            status="error",
            message=str(e),
        )


async def goal_nudge_routine() -> RoutineResult:
    """Routine: Check active plans and nudge for next actions."""
    try:
        planner = PlannerService()
        await planner.initialize()
        plans = await planner.get_active_plans()
        await planner.close()

        if not plans:
            return RoutineResult(
                routine_name="goal_nudge",
                status="skipped",
                message="No active plans to nudge.",
            )

        first_plan = plans[0]
        pending_steps = [s for s in first_plan.steps if s.status.value == "pending"]

        if pending_steps:
            next_step = pending_steps[0]
            nudge_msg = f"Goal '{first_plan.goal}': Next step is '{next_step.title}'."
            notifier = NotificationService()
            notifier.send_notification(
                title="🎯 Goal Nudge",
                message=nudge_msg,
                priority="normal",
            )
            return RoutineResult(
                routine_name="goal_nudge",
                status="success",
                message=nudge_msg,
                data={"goal": first_plan.goal, "step": next_step.title},
            )

        return RoutineResult(
            routine_name="goal_nudge",
            status="skipped",
            message="All current plan steps completed or in progress.",
        )
    except Exception as e:
        logger.error(f"Error in goal_nudge_routine: {e}")
        return RoutineResult(
            routine_name="goal_nudge",
            status="error",
            message=str(e),
        )


async def learning_insight_routine() -> RoutineResult:
    """Routine: Analyze interaction logs and surface new insights."""
    try:
        learning = LearningService()
        await learning.initialize()
        patterns = await learning.detect_patterns()
        insights = await learning.get_insights()
        await learning.close()

        msg = f"Analyzed behavior: detected {len(patterns)} patterns and generated {len(insights)} insights."
        return RoutineResult(
            routine_name="learning_insight",
            status="success",
            message=msg,
            data={"patterns_count": len(patterns), "insights_count": len(insights)},
        )
    except Exception as e:
        logger.error(f"Error in learning_insight_routine: {e}")
        return RoutineResult(
            routine_name="learning_insight",
            status="error",
            message=str(e),
        )
