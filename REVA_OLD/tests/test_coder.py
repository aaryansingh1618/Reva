"""Tests for Coding Assistant Engine."""

from __future__ import annotations

import pytest

from reva.coder.git_tools import GitService
from reva.coder.inspector import CodeInspector
from reva.coder.service import CodingAssistantService


class TestGitService:
    def test_git_status(self):
        git_srv = GitService()
        status = git_srv.get_status()

        assert "is_git_repo" in status
        if status["is_git_repo"]:
            assert "branch" in status
            assert "untracked_files" in status

    def test_git_diff(self):
        git_srv = GitService()
        diff = git_srv.get_diff()
        assert isinstance(diff, str)


class TestCodeInspector:
    def test_search_codebase(self):
        inspector = CodeInspector()
        results = inspector.search_codebase("class BrainService", max_results=5)

        assert len(results) >= 1
        assert any("src/reva/brain/service.py" in r["file"].replace("\\", "/") for r in results)

    def test_inspect_file(self):
        inspector = CodeInspector()
        res = inspector.inspect_file("src/reva/main.py")

        assert res["status"] == "success"
        assert res["total_lines"] > 0
        assert "preview" in res


class TestCodingAssistantService:
    @pytest.mark.asyncio
    async def test_refactor_code(self):
        coder = CodingAssistantService()
        result = await coder.refactor_code(
            code_or_path="def add(a, b): return a + b",
            instruction="Add type hints and docstring",
        )
        assert isinstance(result, str)
        assert len(result) > 0
