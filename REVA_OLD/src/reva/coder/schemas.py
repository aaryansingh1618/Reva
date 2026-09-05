"""Pydantic schemas for the Coding Assistant Engine."""

from __future__ import annotations

from pydantic import BaseModel, Field


class CommitRequest(BaseModel):
    """Request to commit git changes."""

    message: str = Field(..., description="Git commit message")
    stage_all: bool = True


class SearchCodeRequest(BaseModel):
    """Request to search codebase for a string/symbol."""

    query: str
    max_results: int = 20


class RefactorRequest(BaseModel):
    """Request to refactor code snippet or file."""

    code_or_path: str
    instruction: str
