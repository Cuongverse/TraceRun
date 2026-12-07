import json
from typing import Any

from pydantic import ValidationError

from src.telemetry.models import FailureMode, SpanType
from src.telemetry.tracer import Tracer

from .cache import ToolCache
from .guardrails import (
    RuntimeConfig,
    SandboxViolationError,
    ToolCall,
    ToolName,
    ToolTimeoutError,
)
from .llm_client import LLMClient
from .tools import WorkspaceTools

SYSTEM_PROMPT = """
    You are a Python debugging agent.
    Respond ONLY with a single JSON object in this exact schema:
    {"thought": "<brief reasoning>", "tool": "<tool_name>", "args": {<tool_args>}}

    Available tools:
    - list_files: args = {}
    - read_file: args = {"path": "<relative file path>"}
    - apply_patch: args = {"path": "<relative file path>", "new_code": "<full updated file contents>"}
    - run_pytest: args = {}
    - finish: args = {} (call this only after tests pass)
    """

def _execute_tool(tools: WorkspaceTools, call: ToolCall) -> Any:
    match call.tool:
        case ToolName.LIST_FILES:
            return tools.list_files()
        case ToolName.READ_FILE:
            return tools.read_file(call.args["path"])
        case ToolName.APPLY_PATCH:
            return tools.apply_patch(call.args["path"], call.args["new_code"])
        case ToolName.RUN_PYTEST:
            return tools.run_pytest()
        case _:
            return "Unknown Tools"

async def run_agent(task_prompt: str, tools: WorkspaceTools, llm: LLMClient, tracer: Tracer, config: RuntimeConfig | None = None) -> FailureMode:
    config = config or RuntimeConfig()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task_prompt},
    ]
    turn = 0
    total_tokens = 0
    failure_mode = FailureMode.NONE
    cache = ToolCache() if config.use_cache else None
    cacheable = {ToolName.LIST_FILES, ToolName.READ_FILE, ToolName.RUN_PYTEST}

    while turn < config.max_turns:
        with tracer.span(SpanType.LLM, {"turn": turn, "messages": messages}) as s:
            resp = await llm.chat(messages)
            s.output_json = resp.model_dump_json()
        total_tokens += resp.total_tokens

        try:
            call = ToolCall.model_validate_json(resp.content)
        except ValidationError:
            failure_mode = FailureMode.INVALID_JSON
            break

        if call.tool == ToolName.FINISH: break
        try:
            with tracer.span(SpanType.TOOL, {"tool": str(call.tool), "args": call.args}) as s:
                if cache is not None and call.tool in cacheable:
                    hit, cached_val = cache.get(str(call.tool), call.args)
                    if hit:
                        result = cached_val
                    else:
                        result = _execute_tool(tools, call)
                        cache.set(str(call.tool), call.args, result)
                else:
                    result = _execute_tool(tools, call)
                    if cache is not None and call.tool == ToolName.APPLY_PATCH:
                        cache.invalidate()
                s.output_json = json.dumps(result, default=str)
        except ToolTimeoutError:
            failure_mode = FailureMode.TOOL_TIMEOUT
            break
        except (SandboxViolationError, FileNotFoundError, KeyError, OSError, ValueError) as exc:
            result = f"ERROR: {type(exc).__name__}: {exc}"

        messages.append({"role": "assistant", "content": resp.content})
        messages.append({"role": "user", "content": f"Observation: {json.dumps(result, default=str)}"})
            
        turn += 1

    if turn >= config.max_turns and failure_mode == FailureMode.NONE:
        failure_mode = FailureMode.MAX_TURNS

    tracer.finish(total_tokens=total_tokens, failure_mode=failure_mode)
    return failure_mode