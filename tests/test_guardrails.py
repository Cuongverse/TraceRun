import asyncio
import json
from pathlib import Path

import pytest

from src.runtime.agent import run_agent
from src.runtime.guardrails import (
    RuntimeConfig,
    SandboxViolationError,
    ToolTimeoutError,
    resolve_safe_path,
)
from src.runtime.llm_client import LLMResponse
from src.runtime.tools import WorkspaceTools
from src.telemetry.db import init_db
from src.telemetry.models import FailureMode, Run
from src.telemetry.tracer import Tracer


class FakeLLM:
    def __init__(self, reply: str) -> None:
        self.reply = reply

    async def chat(self, messages: list[dict[str, str]], temperature: float = 0.0) -> LLMResponse:
        return LLMResponse(
            content=self.reply,
            ttft_ms=1.0,
            tpot_ms=1.0,
            total_ms=2.0,
            total_tokens=10,
        )
    
def test_sandbox_blocks_path_traversal(tmp_path: Path):
    with pytest.raises(SandboxViolationError):
        resolve_safe_path(tmp_path, "../escape.txt")

def test_tool_timeout_raises_error(tmp_path: Path):
    tools = WorkspaceTools(tmp_path, timeout_s=0.5)
    tools.apply_patch("test_hang.py", "import time\ndef test_hang(): time.sleep(3)\n")
    with pytest.raises(ToolTimeoutError):
        tools.run_pytest()

def test_agent_classifies_invalid_json_and_max_turns(tmp_path: Path):
    tools = WorkspaceTools(tmp_path)
    conn = init_db(":memory:")

    # invalid JSON
    fm1 = asyncio.run(
        run_agent(
            "task",
            tools,
            FakeLLM("not json"),
            Tracer(conn, Run(config_name="test", model="fake")),
        )
    )
    assert fm1 == FailureMode.INVALID_JSON

    # Max turns exceed test
    loop_reply = json.dumps({"thouhght": "loop", "tool": "list_files", "args": {}})
    fm2 = asyncio.run(
        run_agent(
            "task",
            tools,
            FakeLLM(loop_reply),
            Tracer(conn, Run(config_name="test", model="fake")),
            RuntimeConfig(max_turns=2),
        )
    )
    assert fm2 == FailureMode.MAX_TURNS