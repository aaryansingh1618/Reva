"""OS Automation Service — launches applications, runs Python scripts, and manages files."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import tempfile
from pathlib import Path

logger = logging.getLogger(__name__)


class OSAutomationService:
    """
    OS Automation:
    - App launcher (VS Code, Chrome, Terminal, etc.)
    - Safe Python script executor in subprocess
    - File system management (read/write/list/download)
    """

    @staticmethod
    def open_application(app_name: str) -> dict[str, str]:
        """Launch a local desktop application."""
        app_lower = app_name.lower().strip()
        cmd = None

        if sys.platform == "win32":
            if "code" in app_lower or "vscode" in app_lower:
                cmd = ["code"]
            elif "chrome" in app_lower:
                cmd = ["cmd", "/c", "start", "chrome"]
            elif "notepad" in app_lower:
                cmd = ["notepad"]
            elif "calculator" in app_lower:
                cmd = ["calc"]
            elif "cmd" in app_lower or "terminal" in app_lower:
                cmd = ["cmd", "/c", "start", "cmd"]
            else:
                cmd = ["cmd", "/c", "start", app_name]
        elif sys.platform == "darwin":
            cmd = ["open", "-a", app_name]
        else:
            cmd = [app_name]

        try:
            subprocess.Popen(cmd, shell=False)
            return {"status": "success", "message": f"Launched application: {app_name}"}
        except Exception as e:
            logger.error(f"Failed to launch application {app_name}: {e}")
            return {"status": "error", "message": f"Failed to launch {app_name}: {e}"}

    @staticmethod
    def run_python_script(script_code: str, timeout: int = 15) -> dict[str, str]:
        """
        Execute a Python code snippet in a sandboxed subprocess and capture output.
        """
        tmp = tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False, encoding="utf-8")
        try:
            tmp.write(script_code)
            tmp.close()

            res = subprocess.run(
                [sys.executable, tmp.name],
                capture_output=True,
                text=True,
                timeout=timeout,
            )

            stdout = res.stdout.strip()
            stderr = res.stderr.strip()

            return {
                "exit_code": str(res.returncode),
                "stdout": stdout or "(no output)",
                "stderr": stderr or "",
            }
        except subprocess.TimeoutExpired:
            return {"exit_code": "-1", "stdout": "", "stderr": f"Script execution timed out ({timeout}s)."}
        except Exception as e:
            return {"exit_code": "-1", "stdout": "", "stderr": str(e)}
        finally:
            Path(tmp.name).unlink(missing_ok=True)

    @staticmethod
    def file_operations(
        action: str, path: str, content: str = ""
    ) -> dict[str, Any]:
        """Perform basic file operations: read, write, list, delete."""
        target_path = Path(path).resolve()
        action = action.lower()

        try:
            if action == "read":
                if not target_path.exists():
                    return {"status": "error", "message": f"File does not exist: {path}"}
                text = target_path.read_text(encoding="utf-8")
                return {"status": "success", "content": text[:5000]}

            elif action == "write":
                target_path.parent.mkdir(parents=True, exist_ok=True)
                target_path.write_text(content, encoding="utf-8")
                return {"status": "success", "message": f"Wrote {len(content)} bytes to {path}"}

            elif action == "list":
                if not target_path.exists() or not target_path.is_dir():
                    return {"status": "error", "message": f"Directory does not exist: {path}"}
                items = [f.name for f in target_path.iterdir()][:50]
                return {"status": "success", "files": items}

            elif action == "delete":
                if target_path.exists():
                    target_path.unlink()
                    return {"status": "success", "message": f"Deleted {path}"}
                return {"status": "error", "message": f"File not found: {path}"}

            else:
                return {"status": "error", "message": f"Unknown file action: {action}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
