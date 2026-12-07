import json
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from .db import insert_run, insert_span, update_run
from .models import FailureMode, Run, Span, SpanType


class Tracer:
    def __init__(self, conn: sqlite3.Connection, run: Run):
        self.conn = conn
        self.run = run
        self._step_idx = 0
        self._run_start = time.perf_counter()
        insert_run(self.conn, self.run)

    @contextmanager
    def span(self, span_type: SpanType, input_data: Any) -> Iterator[Span]:
        input_json = json.dumps(input_data, default=str)
        span = Span(run_id=self.run.run_id, step_idx=self._step_idx, span_type=span_type, input_json=input_json)
        self._step_idx += 1
        t0 = time.perf_counter()
        try:
            yield span
        except Exception as exc:
            span.error = f"{type(exc).__name__}:{exc}"
            raise
        finally:
            span.latency_ms = (time.perf_counter() - t0) * 1000
            insert_span(self.conn, span)

    def finish(self, pass_rate: float = 0.0, total_tokens: int = 0, failure_mode: FailureMode = FailureMode.NONE) -> None:
        self.run.pass_rate = pass_rate
        self.run.total_tokens = total_tokens
        self.run.failure_mode = failure_mode
        self.run.total_latency_ms = (time.perf_counter() - self._run_start) * 1000
        update_run(self.conn, self.run)