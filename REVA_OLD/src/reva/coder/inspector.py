"""Codebase Inspector — searches symbols and analyzes repository files."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class CodeInspector:
    """
    Codebase Inspector:
    - Searches repository files for symbols, functions, or text patterns.
    - Inspects file structure and returns file summaries.
    """

    def __init__(self, root_dir: str = ".") -> None:
        self._root_dir = Path(root_dir).resolve()

    def search_codebase(self, query: str, max_results: int = 20) -> list[dict[str, Any]]:
        """Search workspace files for a text string or pattern."""
        results = []
        query_lower = query.lower()

        # Search recursively through Python, Markdown, HTML, JS, JSON files
        valid_extensions = {".py", ".md", ".json", ".toml", ".html", ".js", ".ts", ".txt"}

        for path in self._root_dir.rglob("*"):
            if path.is_file() and path.suffix in valid_extensions:
                # Exclude virtual environment and cache folders
                if any(part in path.parts for part in {".venv", "venv", "__pycache__", ".git", "data"}):
                    continue

                try:
                    text = path.read_text(encoding="utf-8", errors="ignore")
                    lines = text.splitlines()
                    for idx, line in enumerate(lines):
                        if query_lower in line.lower():
                            results.append({
                                "file": str(path.relative_to(self._root_dir)),
                                "line_number": idx + 1,
                                "line_content": line.strip(),
                            })
                            if len(results) >= max_results:
                                break
                except Exception:
                    pass

            if len(results) >= max_results:
                break

        return results

    def inspect_file(self, file_path: str) -> dict[str, Any]:
        """Inspect a file and return total lines, size, and top content."""
        target = (self._root_dir / file_path).resolve()
        if not target.exists() or not target.is_file():
            return {"status": "error", "message": f"File not found: {file_path}"}

        try:
            content = target.read_text(encoding="utf-8", errors="ignore")
            lines = content.splitlines()
            return {
                "status": "success",
                "file": file_path,
                "total_lines": len(lines),
                "size_bytes": target.stat().st_size,
                "preview": "\n".join(lines[:100]),
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}
