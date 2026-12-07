import json

import pytest

from src.telemetry.db import get_spans_for_run, init_db
from src.telemetry.models import FailureMode, Run, SpanType
from src.telemetry.tracer import Tracer


def test_tracer_records_run_and_spans() -> None:
    conn = init_db(":memory:")
    run = Run(config_name="baseline", model="gpt-4o-mini")
    tracer = Tracer(conn,run)
    with tracer.span(SpanType.LLM, {"prompt":"hello"}) as s:
        s.output_json = json.dumps({"reply": "world"})

    tracer.finish(pass_rate=1.0, total_tokens=42, failure_mode=FailureMode.NONE)
    spans = get_spans_for_run(conn, run.run_id)
    row = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run.run_id,)).fetchone()

    assert len(spans) == 1
    assert spans[0].step_idx == 0
    assert row["pass_rate"] == 1.0
    assert row["total_tokens"] == 42

def test_tracer_records_error_on_exception() -> None:
    conn = init_db(":memory:")
    run = Run(config_name="baseline", model="gpt-4o-mini")
    tracer = Tracer(conn, run)

    with pytest.raises(ValueError), tracer.span(SpanType.TOOL, {"cmd": "bad"}):
        raise ValueError("boom")

    spans = get_spans_for_run(conn, run.run_id)
    assert len(spans) == 1
    assert spans[0].error is not None
    assert "ValueError" in spans[0].error
