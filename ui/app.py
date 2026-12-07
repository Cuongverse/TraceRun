import json
import sqlite3
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

st.set_page_config(
    page_title="TraceRun — Agent telemetry dashboard",
    page_icon=":material/monitoring:",
    layout="wide",
)


def _format_duration(ms: float) -> str:
    if ms >= 1000:
        return f"{ms / 1000:.2f} s"
    return f"{ms:.1f} ms"


def _safe_json_loads(raw: str) -> Any:
    try:
        return json.loads(raw)
    except (TypeError, json.JSONDecodeError):
        return raw


def _extract_ttft(output_json: str) -> float | None:
    parsed = _safe_json_loads(output_json)
    if isinstance(parsed, dict) and isinstance(parsed.get("ttft_ms"), (int, float)):
        return float(parsed["ttft_ms"])
    return None


@st.cache_data(ttl="30s", show_spinner="Loading telemetry database...")
def load_telemetry(db_path_str: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    conn = sqlite3.connect(db_path_str)
    try:
        runs = pd.read_sql_query("SELECT * FROM runs", conn)
        spans = pd.read_sql_query(
            "SELECT * FROM spans ORDER BY run_id, step_idx ASC", conn
        )
    finally:
        conn.close()

    if runs.empty:
        return runs, spans

    llm_spans = spans[spans["span_type"] == "llm"].copy()
    if not llm_spans.empty:
        turns = llm_spans.groupby("run_id").size().rename("turns")
        llm_spans["ttft_ms"] = llm_spans["output_json"].map(_extract_ttft)
        avg_ttft = llm_spans.groupby("run_id")["ttft_ms"].mean().rename("avg_ttft_ms")
        runs = runs.merge(turns, on="run_id", how="left")
        runs = runs.merge(avg_ttft, on="run_id", how="left")
    else:
        runs["turns"] = 0
        runs["avg_ttft_ms"] = None

    runs["turns"] = runs["turns"].fillna(0).astype(int)
    runs["status"] = runs["pass_rate"].map(lambda r: "Pass" if r >= 1.0 else "Fail")
    return runs, spans


def reset_filters() -> None:
    st.session_state.filter_models = []
    st.session_state.filter_configs = []
    st.session_state.filter_failures = []


with st.sidebar:
    st.subheader("Data source", icon=":material/database:")
    db_path = st.text_input("SQLite database path", value="tracerun.db", key="db_path")
    if st.button("Refresh data", icon=":material/refresh:", width="stretch"):
        load_telemetry.clear()

if not Path(db_path).exists():
    st.title("TraceRun telemetry dashboard", icon=":material/monitoring:", anchor=False)
    st.info(
        "Run `uv run python -m src.eval.runner` to generate `tracerun.db`, then refresh.",
        title="No database found yet",
        icon=":material/info:",
    )
    st.stop()

runs_df, spans_df = load_telemetry(db_path)

if runs_df.empty:
    st.title("TraceRun telemetry dashboard", icon=":material/monitoring:", anchor=False)
    st.warning(
        "The database exists, but no benchmark runs have been recorded yet.",
        title="No runs recorded",
        icon=":material/warning:",
    )
    st.stop()

all_models = sorted(runs_df["model"].dropna().unique().tolist())
all_configs = sorted(runs_df["config_name"].dropna().unique().tolist())
all_failures = sorted(runs_df["failure_mode"].dropna().unique().tolist())

with st.sidebar:
    st.subheader("Filters", icon=":material/tune:")
    if len(all_models) <= 5:
        selected_models = st.pills(
            "Models", all_models, selection_mode="multi", key="filter_models"
        )
    else:
        selected_models = st.multiselect("Models", all_models, key="filter_models")

    if len(all_configs) <= 5:
        selected_configs = st.pills(
            "Configs", all_configs, selection_mode="multi", key="filter_configs"
        )
    else:
        selected_configs = st.multiselect("Configs", all_configs, key="filter_configs")

    selected_failures = st.pills(
        "Failure modes", all_failures, selection_mode="multi", key="filter_failures"
    )
    st.button(
        "Reset filters",
        icon=":material/restart_alt:",
        type="tertiary",
        on_click=reset_filters,
    )

filtered_runs = runs_df.copy()
if selected_models:
    filtered_runs = filtered_runs[filtered_runs["model"].isin(selected_models)]
if selected_configs:
    filtered_runs = filtered_runs[filtered_runs["config_name"].isin(selected_configs)]
if selected_failures:
    filtered_runs = filtered_runs[filtered_runs["failure_mode"].isin(selected_failures)]

with st.container(horizontal=True, vertical_alignment="center"):
    st.title("TraceRun telemetry dashboard", icon=":material/monitoring:", anchor=False)

active_scope = (
    f"Showing **{len(filtered_runs)}** of {len(runs_df)} runs from `{db_path}`"
    + (f" · Models: {', '.join(selected_models)}" if selected_models else "")
    + (f" · Configs: {', '.join(selected_configs)}" if selected_configs else "")
    + (f" · Failures: {', '.join(selected_failures)}" if selected_failures else "")
)
st.caption(active_scope)

if filtered_runs.empty:
    st.warning(
        "No runs match the current sidebar filters. Click Reset filters to see all runs.",
        title="No matching runs",
        icon=":material/filter_list:",
    )
    st.stop()

# Top-level KPI row
total_runs = len(filtered_runs)
pass_count = int((filtered_runs["pass_rate"] >= 1.0).sum())
pass_pct = filtered_runs["pass_rate"].mean() * 100
p50_ms = float(filtered_runs["total_latency_ms"].median())
total_tokens = int(filtered_runs["total_tokens"].sum())
avg_turns = float(filtered_runs["turns"].mean())

with st.container(horizontal=True):
    st.metric("Total runs", f"{total_runs:,}", border=True)
    st.metric(
        "Pass rate",
        f"{pass_pct:.1f}%",
        help=f"{pass_count} of {total_runs} runs passed pytest grading",
        border=True,
    )
    st.metric("Median latency (p50)", _format_duration(p50_ms), border=True)
    st.metric("Avg turns / run", f"{avg_turns:.2f}", border=True)
    st.metric("Total tokens", f"{total_tokens:,}", border=True)

tab_compare, tab_waterfall, tab_failures = st.tabs(
    [
        ":material/leaderboard: Config comparison",
        ":material/account_tree: Trace waterfall",
        ":material/bug_report: Failure modes & runs",
    ]
)

with tab_compare:
    summary = (
        filtered_runs.groupby(["config_name", "model"], as_index=False)
        .agg(
            runs=("run_id", "count"),
            pass_pct=("pass_rate", lambda s: round(s.mean() * 100, 1)),
            avg_turns=("turns", lambda s: round(s.mean(), 2)),
            avg_ttft_ms=("avg_ttft_ms", lambda s: round(s.mean(), 1) if s.notna().any() else 0.0),
            p50_latency_ms=("total_latency_ms", lambda s: round(s.median(), 1)),
            p95_latency_ms=("total_latency_ms", lambda s: round(s.quantile(0.95), 1)),
            avg_tokens=("total_tokens", lambda s: round(s.mean(), 0)),
        )
        .sort_values(["pass_pct", "p50_latency_ms"], ascending=[False, True])
    )
    summary["label"] = summary["config_name"] + " (" + summary["model"] + ")"

    with st.container(border=True):
        st.subheader("Config leaderboard", icon=":material/table_chart:")
        st.dataframe(
            summary.drop(columns=["label"]),
            hide_index=True,
            width="stretch",
            alt="Config comparison leaderboard showing runs, pass rate, turns, TTFT, p50 and p95 latency, and average tokens",
            column_config={
                "config_name": st.column_config.TextColumn("Config"),
                "model": st.column_config.TextColumn("Model"),
                "runs": st.column_config.NumberColumn("Runs", format="%d"),
                "pass_pct": st.column_config.ProgressColumn(
                    "Pass rate", format="%.1f%%", min_value=0, max_value=100
                ),
                "avg_turns": st.column_config.NumberColumn("Avg turns", format="%.2f"),
                "avg_ttft_ms": st.column_config.NumberColumn("Avg TTFT (ms)", format="%.1f"),
                "p50_latency_ms": st.column_config.NumberColumn("p50 latency (ms)", format="%,.1f"),
                "p95_latency_ms": st.column_config.NumberColumn("p95 latency (ms)", format="%,.1f"),
                "avg_tokens": st.column_config.NumberColumn("Avg tokens", format="%,.0f"),
            },
        )

    col_pass, col_lat = st.columns(2)
    with col_pass, st.container(border=True):
            st.subheader("Pass rate by configuration", icon=":material/check_circle:")
            pass_chart_df = summary[["label", "pass_pct"]].copy()
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "axis", "valueFormatter": "%.1f%%"},
                    "dataset": {"source": pass_chart_df},
                    "xAxis": {"type": "category", "axisLabel": {"interval": 0, "rotate": 12}},
                    "yAxis": {"type": "value", "max": 100, "name": "Pass %"},
                    "series": [
                        {
                            "type": "bar",
                            "name": "Pass rate (%)",
                            "encode": {"x": "label", "y": "pass_pct"},
                            "label": {"show": True, "position": "top", "formatter": "{@pass_pct}%"},
                        }
                    ],
                },
                height=300,
                alt="Pass rate percentage across agent configurations and models",
            )

    with col_lat, st.container(border=True):
            st.subheader("Latency percentiles (p50 vs. p95)", icon=":material/speed:")
            lat_chart_df = summary[["label", "p50_latency_ms", "p95_latency_ms"]].copy()
            st.echarts_chart(
                {
                    "legend": {},
                    "tooltip": {"trigger": "axis", "valueFormatter": "%,.1f ms"},
                    "dataset": {"source": lat_chart_df},
                    "xAxis": {"type": "category", "axisLabel": {"interval": 0, "rotate": 12}},
                    "yAxis": {"type": "value", "name": "ms"},
                    "series": [
                        {
                            "type": "bar",
                            "name": "p50 (ms)",
                            "encode": {"x": "label", "y": "p50_latency_ms"},
                        },
                        {
                            "type": "bar",
                            "name": "p95 (ms)",
                            "encode": {"x": "label", "y": "p95_latency_ms"},
                        },
                    ],
                },
                height=300,
                alt="Median p50 and p95 end-to-end latency in milliseconds by configuration",
            )

with tab_waterfall:
    run_records = filtered_runs.set_index("run_id").to_dict("index")
    run_ids = filtered_runs["run_id"].tolist()

    def _format_run_option(rid: str) -> str:
        rec = run_records[rid]
        status = "PASS" if rec["pass_rate"] >= 1.0 else "FAIL"
        return (
            f"[{status}] {rec['config_name']} · {rec['model']} · "
            f"{rec['failure_mode']} · {_format_duration(rec['total_latency_ms'])} · "
            f"{rec['turns']} turns ({rid[:8]})"
        )

    selected_run_id = st.selectbox(
        "Select a run to inspect",
        options=run_ids,
        format_func=_format_run_option,
        key="selected_run_id",
    )
    run_meta = run_records[selected_run_id]
    run_spans = spans_df[spans_df["run_id"] == selected_run_id].sort_values("step_idx")

    # Run status summary bar
    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center"):
            if run_meta["pass_rate"] >= 1.0:
                st.badge("Passed", icon=":material/check_circle:", color="green")
            else:
                st.badge("Failed", icon=":material/cancel:", color="red")

            fm = run_meta["failure_mode"]
            fm_color = "gray" if fm == "NONE" else "orange"
            st.badge(f"Failure: {fm}", icon=":material/flag:", color=fm_color)
            st.badge(
                f"Config: {run_meta['config_name']}",
                icon=":material/tune:",
                color="blue",
            )
            st.badge(
                f"Model: {run_meta['model']}",
                icon=":material/memory:",
                color="violet",
            )

        with st.container(horizontal=True):
            st.metric("Total latency", _format_duration(run_meta["total_latency_ms"]))
            st.metric("LLM turns", str(run_meta["turns"]))
            st.metric("Total spans", str(len(run_spans)))
            st.metric("Total tokens", f"{int(run_meta['total_tokens']):,}")

    if run_spans.empty:
        st.info("No spans recorded for this run.", icon=":material/info:")
    else:
        with st.container(border=True):
            st.subheader("Step latency breakdown", icon=":material/bar_chart:")
            wf_df = pd.DataFrame(
                {
                    "step": [
                        f"Step {int(r.step_idx)} ({str(r.span_type).upper()})"
                        for r in run_spans.itertuples()
                    ],
                    "llm_ms": [
                        round(float(r.latency_ms), 2) if r.span_type == "llm" else 0.0
                        for r in run_spans.itertuples()
                    ],
                    "tool_ms": [
                        round(float(r.latency_ms), 2) if r.span_type == "tool" else 0.0
                        for r in run_spans.itertuples()
                    ],
                }
            )
            chart_height = max(200, 60 + 28 * len(wf_df))
            st.echarts_chart(
                {
                    "legend": {},
                    "tooltip": {"trigger": "axis", "valueFormatter": "%,.2f ms"},
                    "dataset": {"source": wf_df},
                    "xAxis": {"type": "value", "name": "Latency (ms)"},
                    "yAxis": {"type": "category", "inverse": True},
                    "series": [
                        {
                            "type": "bar",
                            "name": "LLM span (ms)",
                            "stack": "step",
                            "encode": {"x": "llm_ms", "y": "step"},
                        },
                        {
                            "type": "bar",
                            "name": "Tool span (ms)",
                            "stack": "step",
                            "encode": {"x": "tool_ms", "y": "step"},
                        },
                    ],
                },
                height=chart_height,
                alt="Per-step latency breakdown comparing LLM and tool spans for the selected run",
            )

        st.subheader("Step-by-step trace", icon=":material/list_alt:")
        for row in run_spans.itertuples():
            is_llm = row.span_type == "llm"
            has_error = pd.notna(row.error) and bool(str(row.error).strip())
            step_icon = ":material/error:" if has_error else (
                ":material/psychology:" if is_llm else ":material/build:"
            )
            in_obj = _safe_json_loads(row.input_json)
            out_obj = _safe_json_loads(row.output_json)

            subtitle = ""
            if not is_llm and isinstance(in_obj, dict) and "tool" in in_obj:
                subtitle = f" · `{in_obj['tool']}`"
            elif is_llm and isinstance(out_obj, dict) and "ttft_ms" in out_obj:
                subtitle = f" · TTFT {out_obj['ttft_ms']:.0f} ms · {out_obj.get('total_tokens', 0)} tok"

            err_tag = " · ERROR" if has_error else ""
            label = (
                f"Step {int(row.step_idx)} · {str(row.span_type).upper()}"
                f"{subtitle} · {_format_duration(float(row.latency_ms))}{err_tag}"
            )

            with st.expander(label, icon=step_icon, expanded=has_error):
                if has_error:
                    st.error(str(row.error), title="Span error", icon=":material/error:")

                if is_llm and isinstance(out_obj, dict) and "content" in out_obj:
                    parsed_call = _safe_json_loads(out_obj["content"])
                    if isinstance(parsed_call, dict) and "tool" in parsed_call:
                        st.markdown(
                            f"**Tool call:** :blue-badge[{parsed_call.get('tool')}]"
                            + (
                                f" — {parsed_call.get('thought', '')}"
                                if parsed_call.get("thought")
                                else ""
                            )
                        )

                col_in, col_out = st.columns(2)
                with col_in:
                    st.caption("Input payload")
                    if isinstance(in_obj, (dict, list)):
                        st.json(in_obj, expanded=1)
                    else:
                        st.code(str(in_obj))
                with col_out:
                    st.caption("Output payload")
                    if isinstance(out_obj, (dict, list)):
                        st.json(out_obj, expanded=1)
                    else:
                        st.code(str(out_obj))

with tab_failures:
    fm_counts = (
        filtered_runs.groupby(["failure_mode", "config_name"], as_index=False)
        .size()
        .rename(columns={"size": "count"})
    )
    fm_wide = (
        fm_counts.pivot(index="failure_mode", columns="config_name", values="count")
        .fillna(0)
        .astype(int)
        .reset_index()
    )

    with st.container(border=True):
        st.subheader("Failure modes by configuration", icon=":material/bar_chart:")
        st.echarts_chart(
            {
                "legend": {},
                "tooltip": {"trigger": "axis"},
                "dataset": {"source": fm_wide},
                "xAxis": {"type": "category"},
                "yAxis": {"type": "value", "minInterval": 1, "name": "Runs"},
                "series": [
                    {
                        "type": "bar",
                        "name": cfg,
                        "encode": {"x": "failure_mode", "y": cfg},
                    }
                    for cfg in fm_wide.columns[1:]
                ],
            },
            height=300,
            alt="Count of runs by failure mode across configurations",
        )

    with st.container(border=True):
        st.subheader("All filtered runs", icon=":material/table_rows:")
        display_cols = [
            "status",
            "config_name",
            "model",
            "failure_mode",
            "turns",
            "total_latency_ms",
            "total_tokens",
            "run_id",
        ]
        st.dataframe(
            filtered_runs[display_cols],
            hide_index=True,
            width="stretch",
            alt="Detailed table of all filtered benchmark runs with status, failure mode, turns, latency, and token usage",
            column_config={
                "status": st.column_config.TextColumn("Status"),
                "config_name": st.column_config.TextColumn("Config"),
                "model": st.column_config.TextColumn("Model"),
                "failure_mode": st.column_config.TextColumn("Failure mode"),
                "turns": st.column_config.NumberColumn("Turns", format="%d"),
                "total_latency_ms": st.column_config.NumberColumn(
                    "Latency (ms)", format="%,.1f"
                ),
                "total_tokens": st.column_config.NumberColumn("Tokens", format="%,d"),
                "run_id": st.column_config.TextColumn("Run ID"),
            },
        )
