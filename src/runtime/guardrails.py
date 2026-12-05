from enum import StrEnum, auto
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class SandboxViolationError(Exception):
    pass

class ToolTimeoutError(Exception):
    pass

def resolve_safe_path(workspace_root: Path, target_path: str) -> Path:
    root = workspace_root.resolve()
    candidate = (root / target_path).resolve()
    if not candidate.is_relative_to(root):
        raise SandboxViolationError(f"Path '{target_path}' escapes workspace")
    return candidate

class ToolName(StrEnum):
    LIST_FILES = auto()
    READ_FILE = auto()
    APPLY_PATCH = auto()
    RUN_PYTEST = auto()
    FINISH = auto()

class ToolCall(BaseModel):
    thought: str = ""
    tool: ToolName
    args: dict[str, Any] = Field(default_factory=dict)

class RuntimeConfig(BaseModel):
    max_turns: int = Field(default=10, ge=1)
    tool_timeout_s: float = Field(default=5.0, gt=0.0)
    use_cache: bool = False