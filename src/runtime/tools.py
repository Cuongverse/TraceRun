# tools that AI agent can call
import subprocess
import sys
from pathlib import Path
from typing import Any

from .guardrails import ToolTimeoutError, resolve_safe_path


class WorkspaceTools:
    def __init__(self, workspace_root: Path, timeout_s: float = 5.0) -> None:
        self.workspace_root = workspace_root.resolve()
        self.timeout_s = timeout_s

    def list_files(self) -> list[str]:
        # ignored file patterns
        ignored = {"__pycache__", ".pytest_cache", ".git", ".venv"}
        files: list[str] = []

        # find all files
        for p in self.workspace_root.rglob("*"):
            if not p.is_file():
                continue
            #p.parts splits the path into folder names, e.g. ('...', '__pycache__', 'a.pyc')
            if any(part in ignored for part in p.parts):
                continue
            files.append(p.relative_to(self.workspace_root).as_posix()) 

        return sorted(files)

    def read_file(self, path: str) -> str:
        safe_path = resolve_safe_path(self.workspace_root, path)
        if (not safe_path.is_file()):
            raise FileNotFoundError(f"File not found: {path}")
        return safe_path.read_text(encoding="utf-8") # reads raw bytes from safe_path an translates them into Python Unicode Strings.

    def apply_patch(self, path: str, new_code: str) -> str:
        safe_path = resolve_safe_path(self.workspace_root, path)
        safe_path.parent.mkdir(parents=True, exist_ok=True)
        safe_path.write_text(new_code, encoding="utf-8")
        return f"Updated {path} ({len(new_code)} chars)"

    def run_pytest(self) -> dict[str, Any]:
        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", "-q"],
                check=False, 
                cwd=self.workspace_root,
                capture_output=True,
                text=True,
                timeout=self.timeout_s,
            )
            return {"returncode": proc.returncode, "passed": proc.returncode == 0, "stdout": proc.stdout, "stderr": proc.stderr}
        except subprocess.TimeoutExpired as exc:
            raise ToolTimeoutError(f"pytest timed out after {self.timeout_s}s") from exc
