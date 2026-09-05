"""Context Orchestrator Service — aggregates state across all 12 Reva systems."""

from __future__ import annotations

import logging
from datetime import datetime

from reva.context.schemas import UnifiedContext
from reva.devices.service import DeviceService
from reva.health.service import HealthService
from reva.learning.service import LearningService
from reva.memory.service import MemoryService
from reva.personality.service import PersonalityService
from reva.planner.service import PlannerService
from reva.security.service import SecurityService

logger = logging.getLogger(__name__)


class ContextOrchestrator:
    """
    System Orchestration Layer:
    Collects state from all 12 core Reva systems into a single UnifiedContext object.
    """

    def __init__(
        self,
        memory_service: MemoryService | None = None,
        personality_service: PersonalityService | None = None,
    ) -> None:
        self._memory = memory_service
        self._personality = personality_service

    async def build_context(self, user_query: str = "") -> UnifiedContext:
        """Fetch state asynchronously across all systems."""
        facts = []
        goals = []
        if self._memory:
            try:
                fact_records = await self._memory.get_facts()
                facts = [f.content for f in fact_records]
                goal_records = await self._memory.get_goals()
                goals = [g.content for g in goal_records]
            except Exception as e:
                logger.warning(f"Failed to fetch memory context: {e}")

        mode = self._personality.current_mode if self._personality else "friend"

        # Planner context
        active_plans = []
        try:
            planner = PlannerService()
            await planner.initialize()
            plans = await planner.get_active_plans()
            await planner.close()
            active_plans = [{"goal": p.goal, "progress": p.progress} for p in plans]
        except Exception as e:
            logger.warning(f"Failed to fetch planner context: {e}")

        # Health context
        health_summary = {}
        try:
            health = HealthService()
            await health.initialize()
            dash = await health.get_dashboard(days=7)
            await health.close()
            health_summary = {
                "total_logs": dash.total_logs,
                "metrics_tracked": [m.metric_type.value for m in dash.metrics],
            }
        except Exception as e:
            logger.warning(f"Failed to fetch health context: {e}")

        # Learning context
        learning_insights = []
        try:
            learning = LearningService()
            await learning.initialize()
            insights = await learning.get_insights()
            await learning.close()
            learning_insights = [i.insight for i in insights]
        except Exception as e:
            logger.warning(f"Failed to fetch learning context: {e}")

        # Devices context
        device_status = []
        try:
            devices = DeviceService()
            await devices.initialize()
            devs = await devices.list_devices()
            await devices.close()
            device_status = [{"name": d.name, "type": d.device_type.value, "status": d.connection_status.value} for d in devs]
        except Exception as e:
            logger.warning(f"Failed to fetch device context: {e}")

        # Security context
        security_status = {}
        try:
            sec = SecurityService()
            await sec.initialize()
            status = await sec.get_security_status()
            await sec.close()
            security_status = {
                "key_loaded": status.encryption_key_loaded,
                "active_permissions": status.active_permissions,
            }
        except Exception as e:
            logger.warning(f"Failed to fetch security context: {e}")

        return UnifiedContext(
            user_query=user_query,
            memory_facts=facts,
            memory_goals=goals,
            active_plans=active_plans,
            health_summary=health_summary,
            learning_insights=learning_insights,
            device_status=device_status,
            security_status=security_status,
            active_personality_mode=mode,
            timestamp=datetime.now(),
        )

    def format_for_brain(self, ctx: UnifiedContext) -> str:
        """Format UnifiedContext into a clean markdown block for LLM prompt context."""
        parts = []

        if ctx.memory_facts:
            parts.append(f"Facts: {', '.join(ctx.memory_facts)}")
        if ctx.memory_goals:
            parts.append(f"Goals: {', '.join(ctx.memory_goals)}")
        if ctx.active_plans:
            plans_str = ", ".join([f"{p['goal']} ({p['progress']:.0f}%)" for p in ctx.active_plans])
            parts.append(f"Active Plans: {plans_str}")
        if ctx.health_summary.get("metrics_tracked"):
            parts.append(f"Health Tracking: {', '.join(ctx.health_summary['metrics_tracked'])}")
        if ctx.learning_insights:
            parts.append(f"Learned Insights: {'; '.join(ctx.learning_insights[:2])}")
        if ctx.device_status:
            dev_str = ", ".join([f"{d['name']} ({d['status']})" for d in ctx.device_status])
            parts.append(f"Connected Devices: {dev_str}")

        return "\n".join(parts)
