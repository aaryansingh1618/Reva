"""Git automation service using GitPython."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import git

logger = logging.getLogger(__name__)


class GitService:
    """
    Git Automation Service:
    - Queries repository status, untracked, modified, and staged files.
    - Captures `git diff` outputs.
    - Stages changes and commits with automated or user-specified messages.
    """

    def __init__(self, repo_path: str = ".") -> None:
        self._repo_path = Path(repo_path).resolve()
        self._repo: git.Repo | None = None

    def initialize(self) -> None:
        """Initialize Git repo connection."""
        try:
            self._repo = git.Repo(self._repo_path, search_parent_directories=True)
            logger.info(f"Git repository initialized at {self._repo.working_dir}")
        except Exception as e:
            logger.warning(f"Git repo initialization failed for {self._repo_path}: {e}")
            self._repo = None

    def get_status(self) -> dict[str, Any]:
        """Get repository status (untracked, modified, staged files)."""
        if not self._repo:
            self.initialize()

        if not self._repo:
            return {"is_git_repo": False, "message": "Not a valid Git repository."}

        untracked = self._repo.untracked_files
        diff_modified = [item.a_path for item in self._repo.index.diff(None)]

        diff_staged = []
        try:
            diff_staged = [item.a_path for item in self._repo.index.diff("HEAD")]
        except Exception:
            pass

        branch_name = "main"
        try:
            branch_name = self._repo.active_branch.name
        except Exception:
            pass

        return {
            "is_git_repo": True,
            "branch": branch_name,
            "is_dirty": self._repo.is_dirty(),
            "untracked_files": untracked,
            "modified_files": diff_modified,
            "staged_files": diff_staged,
        }

    def get_diff(self) -> str:
        """Get git diff for unstaged and staged changes."""
        if not self._repo:
            self.initialize()

        if not self._repo:
            return "Not a valid Git repository."

        diff_unstaged = self._repo.git.diff()
        diff_staged = self._repo.git.diff("--staged")

        output = []
        if diff_staged:
            output.append("=== Staged Changes ===\n" + diff_staged)
        if diff_unstaged:
            output.append("=== Unstaged Changes ===\n" + diff_unstaged)

        return "\n\n".join(output) if output else "No modified or staged changes."

    def commit(self, message: str, stage_all: bool = True) -> dict[str, Any]:
        """
        Stage all modified/untracked files and commit.
        """
        if not self._repo:
            self.initialize()

        if not self._repo:
            return {"status": "error", "message": "Not a valid Git repository."}

        try:
            if stage_all:
                self._repo.git.add(A=True)

            commit_obj = self._repo.index.commit(message)
            return {
                "status": "success",
                "commit_hash": commit_obj.hexsha[:8],
                "message": f"Committed successfully ({commit_obj.hexsha[:8]}): {message}",
            }
        except Exception as e:
            logger.error(f"Git commit failed: {e}")
            return {"status": "error", "message": f"Commit failed: {e}"}

    def get_log(self, max_count: int = 5) -> list[dict[str, str]]:
        """Get recent commit history."""
        if not self._repo:
            self.initialize()

        if not self._repo:
            return []

        commits = []
        for c in self._repo.iter_commits(max_count=max_count):
            commits.append({
                "hash": c.hexsha[:8],
                "author": c.author.name,
                "message": c.summary,
                "date": c.committed_datetime.isoformat(),
            })
        return commits
