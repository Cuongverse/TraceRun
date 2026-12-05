# TraceRun

**A lightweight, deterministic AI agent runtime, SQLite flight recorder, and run-comparison benchmark harness in pure Python.**

TraceRun is built to make AI agent behavior **observable, reproducible, and measurable**. Instead of treating an agent as a black box, TraceRun records every LLM call and tool execution as structured spans in SQLite, measures real streaming latency (**TTFT** and **TPOT**), enforces strict sandbox/schema guardrails, and lets you A/B-test prompt strategies, models, or caching configs across a curated suite of Python bug-fix benchmarks.

---

## Key Capabilities

* **Deterministic ReAct Runtime (`src/runtime/`)** — Bounded `Thought -> Tool Call -> Observation` loop with strict Pydantic tool-call validation, automated failure classification (`INVALID_JSON`, `MAX_TURNS`, `TOOL_TIMEOUT`), and an optional SHA-256 caching layer for repeated tool/LLM calls.
* **Streaming Latency Profiling** — Async LLM client (`openai` / `ollama` compatible) capturing exact **Time-to-First-Token (TTFT)**, **Time-per-Output-Token (TPOT)**, total latency, and token usage.
* **Sandboxed Tool Execution** — Workspace-restricted file inspection, patching, and `pytest` execution wrapped in `subprocess.run(..., timeout=5)` so infinite loops or path-traversal attempts cannot hang or escape the runtime.
* **SQLite "Flight Recorder" (`src/telemetry/`)** — Zero-infrastructure span-level telemetry persisted in a local SQLite database (`runs` and `spans` tables) via a crash-safe context manager.
* **Automated Benchmark Harness (`src/eval/`)** — Reproducible CLI runner comparing **Config A vs. Config B** across 15+ self-contained buggy Python repositories, auto-graded via `pytest`.
* **Interactive Trace & Comparison UI (`ui/app.py`)** — Streamlit dashboard featuring a **Config Leaderboard** (Pass %, Avg Turns, p50/p95 Latency, Tokens), **Trace Waterfall** (per-turn LLM vs. tool span breakdown), and **Failure Mode Breakdown**.

---

## Architecture Overview

TraceRun decouples execution, telemetry, evaluation, and visualization so each layer can be tested and evolved independently:

```mermaid
flowchart TD
    Runner["eval/runner.py<br/>(Config A vs Config B)"] --> Agent["runtime/agent.py<br/>(ReAct Loop + Guardrails)"]
    Agent --> LLM["runtime/llm_client.py<br/>(Async Streaming: TTFT/TPOT)"]
    Agent --> Tools["runtime/tools.py<br/>(Sandboxed FS + pytest)"]
    Agent <--> Cache["runtime/cache.py<br/>(SHA-256 Deterministic Cache)"]

    Agent --> Tracer["telemetry/tracer.py<br/>(Span Context Manager)"]
    LLM --> Tracer
    Tools --> Tracer

    Tracer --> DB[("SQLite Flight Recorder<br/>(runs & spans)")]
    Runner --> Grader["eval/grader.py<br/>(Target pytest Verifier)"]
    Grader --> DB

    DB --> UI["ui/app.py<br/>(Streamlit Leaderboard & Waterfall)"]
```

### Why These Design Decisions?

| Component | Decision | Rationale |
| :--- | :--- | :--- |
| **Telemetry Store** | Local SQLite (`runs` + `spans`) | Zero external services to run; supports fast analytical SQL queries for p50/p95 latency and full trace inspection. |
| **Tool Validation** | Strict Pydantic schemas | Catches malformed model outputs early and classifies them as `INVALID_JSON` instead of crashing silently. |
| **Tool Isolation** | Workspace path checks + `subprocess` timeouts | Prevents directory traversal outside the benchmark workspace and stops buggy infinite loops within 5 seconds. |
| **Caching Layer** | SHA-256 of `(tool_name, sorted_args)` | Guarantees deterministic cache hits and lets you toggle `use_cache: bool` to measure exact latency reduction. |
| **Evaluation** | Isolated workspace copies + `pytest` grading | Ensures every benchmark run starts from an identical clean state with objective pass/fail verification. |

---

## Telemetry Data Model

TraceRun stores execution history in two normalized SQLite tables:

### `runs`
Tracks one row per agent task execution.

| Column | Type | Description |
| :--- | :--- | :--- |
| `run_id` | `TEXT (PK)` | Unique identifier for the run |
| `config_name` | `TEXT` | Experiment label (e.g., `baseline_no_cache`, `reflection_cached`) |
| `model` | `TEXT` | LLM model identifier |
| `pass_rate` | `REAL` | Grader outcome (`1.0` pass / `0.0` fail, or fraction of passing tests) |
| `total_latency_ms` | `REAL` | End-to-end wall-clock duration in milliseconds |
| `total_tokens` | `INTEGER` | Cumulative prompt + completion tokens |
| `failure_mode` | `TEXT` | `NONE`, `INVALID_JSON`, `MAX_TURNS`, `TOOL_TIMEOUT`, or `RUNTIME_ERROR` |

### `spans`
Tracks every individual LLM call or tool invocation inside a run.

| Column | Type | Description |
| :--- | :--- | :--- |
| `span_id` | `TEXT (PK)` | Unique identifier for the span |
| `run_id` | `TEXT (FK)` | References `runs(run_id)` |
| `step_idx` | `INTEGER` | Zero-based chronological step index within the run |
| `span_type` | `TEXT` | `"llm"` or `"tool"` |
| `input_json` | `TEXT` | Serialized prompt/messages or tool arguments |
| `output_json` | `TEXT` | Serialized model response, token/TTFT metrics, or tool output |
| `latency_ms` | `REAL` | Monotonic duration captured via `time.perf_counter()` |
| `error` | `TEXT` | Captured exception or timeout message, if any |

---

## Benchmark Results

> [!NOTE]
> Benchmark numbers and Streamlit Trace Waterfall screenshot will be populated here once the Day 5–7 evaluation suite is complete.

| Config | Model | Cache | Pass Rate | Avg Turns | p50 Latency (ms) | p95 Latency (ms) | Total Tokens |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `config_a_baseline` | *TBD* | Off | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |
| `config_b_reflection` | *TBD* | On | *TBD* | *TBD* | *TBD* | *TBD* | *TBD* |

---

## Repository Structure

```text
TraceRun/
├── README.md                  # Architecture, setup, & benchmark results
├── pyproject.toml             # Dependencies (openai/ollama, pydantic, streamlit, pytest)
├── Makefile                   # Shortcuts: `make eval`, `make ui`, `make test`
├── Dockerfile                 # Reproducible container environment
│
├── src/
│   ├── __init__.py
│   ├── runtime/               # Core Agent Execution Engine
│   │   ├── agent.py           # ReAct loop (Thought -> Tool Call -> Observation)
│   │   ├── llm_client.py      # Async LLM wrapper measuring TTFT, TPOT & token usage
│   │   ├── tools.py           # Sandboxed file reader, patcher, grep & pytest runner
│   │   ├── cache.py           # Exact-match SHA-256 cache for repeated tool/LLM calls
│   │   └── guardrails.py      # Max-turn limits, subprocess timeouts, & Pydantic schemas
│   │
│   ├── telemetry/             # SQLite "Flight Recorder"
│   │   ├── db.py              # SQLite connection & schema setup (runs & spans tables)
│   │   ├── tracer.py          # Context manager logging step-level latency & errors
│   │   └── models.py          # Pydantic data models for Run, Span, and FailureMode
│   │
│   └── eval/                  # Automated Benchmark Harness
│       ├── runner.py          # CLI script to run task suites across Config A vs Config B
│       └── grader.py          # Functional correctness verifier (runs target pytest)
│
├── benchmarks/                # Curated Bug-Fix Dataset
│   ├── tasks.jsonl            # 15–20 small Python buggy repo tasks + prompts
│   └── workspaces/            # Isolated sandbox folders containing buggy Python files
│
├── ui/
│   └── app.py                 # Streamlit dashboard (Run Leaderboard, Trace Waterfall, Diffs)
│
└── tests/
    ├── test_tracer.py         # Unit tests for SQLite span logging & failure classification
    └── test_guardrails.py     # Unit tests for timeout & max-turn enforcement
```

---

## Quick Start

### Prerequisites
* Python **3.12+**
* [`uv`](https://docs.astral.sh/uv/) (recommended) or `pip`
* An OpenAI-compatible API key or local [Ollama](https://ollama.com/) instance

### Setup

```bash
# 1. Clone the repository
git clone https://github.com/<your-username>/TraceRun.git
cd TraceRun

# 2. Install dependencies with uv
uv sync

# 3. Configure environment variables (for OpenAI or Ollama)
cp .env.example .env
```

### Common Workflows

```bash
# Run unit tests (tracer, guardrails, cache)
make test          # or: uv run pytest

# Run Config A vs Config B benchmark suite
make eval          # or: uv run python -m src.eval.runner

# Launch the Streamlit trace & comparison dashboard
make ui            # or: uv run streamlit run ui/app.py
```

### Docker

```bash
docker build -t tracerun .
docker run --rm -p 8501:8501 --env-file .env tracerun
```

---

## 7-Day Build Roadmap

- [ ] **Day 1 — Telemetry Schema & SQLite Storage:** `pyproject.toml`, `models.py`, `db.py`, and `tracer.py`.
- [ ] **Day 2 — Sandboxed Tools & Guardrails:** Workspace-safe `list_files`, `read_file`, `apply_patch`, `run_pytest` with timeouts.
- [ ] **Day 3 — Core Agent Loop & Latency Profiling:** Async streaming `llm_client.py` (TTFT/TPOT) and Pydantic-validated `agent.py`.
- [ ] **Day 4 — Deterministic Caching Layer:** SHA-256 `(tool_name, sorted_args)` cache with `use_cache` toggle.
- [ ] **Day 5 — Benchmark Dataset & Eval Harness:** 15 buggy Python tasks in `benchmarks/workspaces/`, `runner.py`, and `grader.py`.
- [ ] **Day 6 — Streamlit Trace & Comparison UI:** Leaderboard, Trace Waterfall, and Failure Mode chart in `ui/app.py`.
- [ ] **Day 7 — Tests, Docker & Final Benchmark:** Unit test suite, `Dockerfile`, `Makefile`, and populated benchmark table.

---

## License

This project is licensed under the terms of the [LICENSE](LICENSE) file.
