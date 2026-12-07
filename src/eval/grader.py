# Stateless verifier
from pathlib import Path

from src.runtime.guardrails import ToolTimeoutError
from src.runtime.tools import WorkspaceTools


def grade_workspace(workspace_dir: Path, timeout_s: float = 5.0) -> float:
    tools = WorkspaceTools(workspace_dir, timeout_s=timeout_s)
    try:
        result = tools.run_pytest()
        return 1.0 if result["passed"] else 0.0
    except ToolTimeoutError:
        return 0.0 

