"""Automation Engine REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from reva.automation.service import AutomationService

router = APIRouter()

_automation_service: AutomationService | None = None


async def get_automation_service() -> AutomationService:
    global _automation_service
    if _automation_service is None:
        _automation_service = AutomationService()
        await _automation_service.initialize()
    return _automation_service


class BrowseRequest(BaseModel):
    url: str


class SearchRequest(BaseModel):
    query: str


class RunPythonRequest(BaseModel):
    code: str


class OpenAppRequest(BaseModel):
    app_name: str


@router.post("/browse")
async def browse_url(
    request: BrowseRequest,
    automation: AutomationService = Depends(get_automation_service),
):
    """Navigate to a URL and extract text content via Playwright."""
    return await automation.browse(request.url)


@router.post("/search")
async def search_web(
    request: SearchRequest,
    automation: AutomationService = Depends(get_automation_service),
):
    """Perform a web search and return top snippets."""
    return await automation.search(request.query)


@router.post("/run-python")
async def run_python_script(
    request: RunPythonRequest,
    automation: AutomationService = Depends(get_automation_service),
):
    """Execute Python code safely in a sandboxed process."""
    return automation.run_python(request.code)


@router.post("/open-app")
async def open_application(
    request: OpenAppRequest,
    automation: AutomationService = Depends(get_automation_service),
):
    """Launch a local desktop application."""
    return automation.open_app(request.app_name)
