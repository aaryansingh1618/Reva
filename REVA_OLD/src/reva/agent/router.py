"""Proactive Agent API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from reva.agent.schemas import AgentStatus, RoutineResult
from reva.agent.service import ProactiveAgent

router = APIRouter()

# Global agent singleton
_agent_instance: ProactiveAgent | None = None


def get_agent_service() -> ProactiveAgent:
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = ProactiveAgent()
    return _agent_instance


@router.get("/status", response_model=AgentStatus)
async def get_agent_status():
    """Get proactive agent scheduler status and routines."""
    agent = get_agent_service()
    return agent.get_status()


@router.get("/routines")
async def list_routines():
    """List all registered proactive routines."""
    agent = get_agent_service()
    return {"routines": [r.model_dump() for r in agent.get_status().routines]}


@router.post("/routines/{name}/run", response_model=RoutineResult)
async def run_routine(name: str):
    """Manually trigger execution of a proactive routine."""
    agent = get_agent_service()
    res = await agent.run_routine(name)
    if res.status == "error" and "not found" in res.message:
        raise HTTPException(status_code=404, detail=res.message)
    return res
