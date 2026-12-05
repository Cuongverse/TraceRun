import asyncio
import json
import os
from pathlib import Path
import shutil
import tempfile

from src.eval.grader import grade_workspace
from src.runtime.agent import run_agent
from src.runtime.guardrails import RuntimeConfig
from src.runtime.llm_client import LLMClient
from src.runtime.tools import WorkspaceTools
from src.telemetry import tracer
from src.telemetry.db import init_db, update_run
from src.telemetry.models import Run
from src.telemetry.tracer import Tracer


def load_tasks(path: Path) -> list[dict[str, str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]

async def run_suite(tasks_path: Path, db_path: Path, model: str, api_key: str | None = None, base_url: str | None = None) -> None:
    conn = init_db(db_path)
    tasks = load_tasks(tasks_path)
    configs = {
        "config_a_no_cache": RuntimeConfig(max_turns=10, use_cache=False),
        "config_b_cached": RuntimeConfig(max_turns=10, use_cache=True),
    }
    for config_name, cfg in configs.items():
        for task in tasks:
            with tempfile.TemporaryDirectory() as tmp:
                tmp_ws = Path(tmp)
                run = Run(config_name=config_name, model=model)
                tracer = Tracer(conn, run)
                shutil.copytree(Path(task["workspace"]), tmp_ws, dirs_exist_ok=True)
                tools = WorkspaceTools(tmp_ws, timeout_s=cfg.tool_timeout_s)
                llm = LLMClient(model=model, api_key=api_key, base_url=base_url)
                failure_mode = await run_agent(task["prompt"], tools, llm, tracer, cfg)
                run.pass_rate = grade_workspace(tmp_ws, timeout_s=cfg.tool_timeout_s)
                update_run(conn, run)
                print(f"[{config_name}]{task['task_id']} -> pass={run.pass_rate} failure={failure_mode} tokens={run.total_tokens}")

if __name__ == "__main__":
    model = os.getenv("TRACERUN_MODEL", "gpt-4o-mini")
    api_key = os.getenv("OPENAI_API_KEY")
    base_url = os.getenv("OPENAI_BASE_URL")

    asyncio.run(run_suite(
        tasks_path=Path("benchmarks/task.jsonl"),
        db_path=Path("tracerun.db"),
        model=model, 
        api_key=api_key, 
        base_url=base_url,
        )
    )
