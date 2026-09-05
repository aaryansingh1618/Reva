"""Coding Assistant Engine REST API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from reva.coder.schemas import CommitRequest, RefactorRequest, SearchCodeRequest
from reva.coder.service import CodingAssistantService
from reva.dependencies import get_brain_service

router = APIRouter()

_coder_service: CodingAssistantService | None = None


def get_coder_service() -> CodingAssistantService:
    global _coder_service
    if _coder_service is None:
        _coder_service = CodingAssistantService()
        _coder_service.initialize()
    return _coder_service


@router.get("/git/status")
async def git_status(
    coder: CodingAssistantService = Depends(get_coder_service),
):
    """Get workspace Git status."""
    return coder.get_git_status()


@router.get("/git/diff")
async def git_diff(
    coder: CodingAssistantService = Depends(get_coder_service),
):
    """Get workspace Git diff."""
    return {"diff": coder.get_git_diff()}


@router.post("/git/commit")
async def git_commit(
    request: CommitRequest,
    coder: CodingAssistantService = Depends(get_coder_service),
):
    """Stage all changes and commit with message."""
    return coder.commit(message=request.message, stage_all=request.stage_all)


@router.post("/search")
async def search_codebase(
    request: SearchCodeRequest,
    coder: CodingAssistantService = Depends(get_coder_service),
):
    """Search codebase for symbols or text strings."""
    return coder.search_code(query=request.query, max_results=request.max_results)


@router.post("/refactor")
async def refactor_code(
    request: RefactorRequest,
    coder: CodingAssistantService = Depends(get_coder_service),
    brain=Depends(get_brain_service),
):
    """Refactor code snippet or file based on natural language instruction."""
    result = await coder.refactor_code(
        code_or_path=request.code_or_path,
        instruction=request.instruction,
        brain_service=brain,
    )
    return {"result": result}
