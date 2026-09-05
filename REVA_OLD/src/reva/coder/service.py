"""Coding Assistant Service — coordinates Git automation, code inspection, and LLM refactoring."""

from __future__ import annotations

import logging
from typing import Any

from reva.coder.git_tools import GitService
from reva.coder.inspector import CodeInspector

logger = logging.getLogger(__name__)


class CodingAssistantService:
    """
    Coding Assistant Engine:
    - Git operations (status, diff, commit, log)
    - Code search & file inspection
    - Automated code refactoring & debugging
    """

    def __init__(self, workspace_path: str = ".") -> None:
        self.git = GitService(repo_path=workspace_path)
        self.inspector = CodeInspector(root_dir=workspace_path)

    def initialize(self) -> None:
        """Initialize Git service."""
        self.git.initialize()

    def get_git_status(self) -> dict[str, Any]:
        """Get git repository status."""
        return self.git.get_status()

    def get_git_diff(self) -> str:
        """Get git diff."""
        return self.git.get_diff()

    def commit(self, message: str, stage_all: bool = True) -> dict[str, Any]:
        """Commit changes."""
        return self.git.commit(message=message, stage_all=stage_all)

    def search_code(self, query: str, max_results: int = 20) -> list[dict[str, Any]]:
        """Search workspace codebase."""
        return self.inspector.search_codebase(query, max_results=max_results)

    async def refactor_code(
        self,
        code_or_path: str,
        instruction: str,
        brain_service=None,
    ) -> str:
        """Refactor code snippet or file based on natural language instruction."""
        code_content = code_or_path

        # If argument points to a file, read it first
        file_info = self.inspector.inspect_file(code_or_path)
        if file_info.get("status") == "success":
            code_content = file_info.get("preview", "")

        prompt = (
            f"You are an expert software engineer. Refactor the following code according to this instruction:\n"
            f"Instruction: {instruction}\n\n"
            f"Code:\n```python\n{code_content}\n```\n\n"
            "Return only the refactored code with a brief explanation of changes."
        )

        if brain_service:
            res = await brain_service.chat(prompt)
            return res.response

        return f"Refactoring plan generated for: {instruction}\n\nOriginal Code Preview:\n{code_content[:300]}"
