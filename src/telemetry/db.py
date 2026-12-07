import sqlite3
from pathlib import Path

from .models import *


def get_connection(db_path: str | Path = "tracerun.db") -> sqlite3.Connection:
    if str(db_path) != ":memory:": # ensure parent folder exists
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db(db_path: str | Path = "tracerun.db") -> sqlite3.Connection:
    conn = get_connection(db_path)
    # .execute for running slq command
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS runs (
            run_id TEXT PRIMARY KEY,
            config_name TEXT NOT NULL,            
            model TEXT NOT NULL,
            pass_rate REAL NOT NULL,
            total_latency_ms REAL NOT NULL,
            total_tokens INTEGER NOT NULL,
            failure_mode TEXT NOT NULL
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS spans (
            span_id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            step_idx INTEGER NOT NULL,
            span_type TEXT NOT NULL,
            input_json TEXT NOT NULL,
            output_json TEXT NOT NULL,
            latency_ms REAL NOT NULL,
            error TEXT,
            FOREIGN KEY (run_id) REFERENCES runs(run_id))"""
    )

    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_spans_run_step ON spans(run_id, step_idx);"
    )
    conn.commit()
    return conn

def insert_run(conn: sqlite3.Connection, run: Run) -> None:
    conn.execute("""
        INSERT INTO runs (
            run_id, config_name, model, pass_rate, total_latency_ms, total_tokens, failure_mode
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run.run_id,
                run.config_name,
                run.model,
                run.pass_rate,
                run.total_latency_ms,
                run.total_tokens,
                str(run.failure_mode),
            ),
    )
    conn.commit()

def update_run(conn: sqlite3.Connection, run: Run) -> None:
    conn.execute("""
        UPDATE runs SET pass_rate = ?,
        total_latency_ms = ?,
        total_tokens = ?,
        failure_mode = ? WHERE run_id = ?
        """,
        (
            run.pass_rate,
            run.total_latency_ms,
            run.total_tokens,
            str(run.failure_mode),
            run.run_id,
        )
    )
    conn.commit()

def insert_span(conn: sqlite3.Connection, span: Span) -> None:
    conn.execute("""
        INSERT INTO spans (
            span_id, run_id, step_idx, span_type, input_json, output_json, latency_ms, error
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                span.span_id,
                span.run_id,
                span.step_idx,
                str(span.span_type),
                span.input_json,
                span.output_json,
                span.latency_ms,
                span.error,
            ),
    )
    conn.commit()

def get_spans_for_run(conn: sqlite3.Connection, run_id: str) -> list[Span]:
    rows = conn.execute("SELECT * FROM spans WHERE run_id = ? ORDER BY step_idx ASC", (run_id,)).fetchall()
    return [Span(**dict(row)) for row in rows]
