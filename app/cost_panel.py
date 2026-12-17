"""Cost & token-usage estimator panel for the Streamlit UI.

core/observability.py's AgentTrace already had a record_metric() method and
a docstring example showing "tokens_used" as a metric — but nothing in the
pipeline actually called it, so the metric never existed. AgentTrace.
extract_from_messages() now captures token usage automatically whenever the
LLM response reports it (see core/observability.py), and this module reads
the resulting trace JSON files back and turns them into a per-run estimate.

Estimates are best-effort: only LLM calls that go through
AgentTrace.extract_from_messages() are counted (this covers the Bronze/
Silver/Gold execution agents, the reporter, and the orchestrator's
supervisor calls). Deterministic steps (Bronze/Silver STTM generation)
never call an LLM, so they contribute no tokens by design.
"""

import glob
import json
from pathlib import Path

import streamlit as st

from core.observability import TRACES_DIR

# Illustrative pricing (USD per 1,000,000 tokens). Actual pricing depends on
# which model you've configured (see GROQ_MODEL in .env) — these numbers are
# a reasonable ballpark for small/medium open-weight models on Groq, not a
# guarantee of your actual bill. Adjust to match your model's published rate.
DEFAULT_PRICE_PER_MILLION_INPUT = 0.20
DEFAULT_PRICE_PER_MILLION_OUTPUT = 0.60


def _load_run_traces(run_id: str) -> list[dict]:
    """Load every trace entry written for this run_id, across all agents."""
    if not run_id:
        return []
    pattern = str(Path(TRACES_DIR) / f"trace_*_{run_id[:8]}.json")
    entries: list[dict] = []
    for path in glob.glob(pattern):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            entries.extend(data if isinstance(data, list) else [data])
        except Exception:
            continue
    return entries


def _aggregate_token_usage(entries: list[dict]) -> dict:
    """Sum tokens per agent and overall from a list of trace entries."""
    per_agent: dict[str, dict] = {}
    total_input = total_output = total_tokens = 0
    metered_calls = 0

    for entry in entries:
        metrics = entry.get("metrics", {}) or {}
        input_tok = metrics.get("input_tokens")
        output_tok = metrics.get("output_tokens")
        total_tok = metrics.get("total_tokens")
        if input_tok is None and output_tok is None and total_tok is None:
            continue  # this step never called an LLM, or usage wasn't reported

        metered_calls += 1
        agent = entry.get("agent", "unknown")
        bucket = per_agent.setdefault(
            agent, {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "calls": 0}
        )
        row_total = total_tok or ((input_tok or 0) + (output_tok or 0))
        bucket["input_tokens"] += input_tok or 0
        bucket["output_tokens"] += output_tok or 0
        bucket["total_tokens"] += row_total
        bucket["calls"] += 1

        total_input += input_tok or 0
        total_output += output_tok or 0
        total_tokens += row_total

    return {
        "per_agent": per_agent,
        "total_input": total_input,
        "total_output": total_output,
        "total_tokens": total_tokens,
        "metered_calls": metered_calls,
        "total_calls": len(entries),
    }


def render_cost_panel(run_id: str) -> None:
    """Render a 'Cost & Token Usage' expander summarizing the current run.

    Renders nothing if there's no run yet, or no trace files for it.
    """
    entries = _load_run_traces(run_id)
    if not entries:
        return

    summary = _aggregate_token_usage(entries)

    with st.expander("💰 Cost & Token Usage (estimate)", expanded=False):
        if summary["metered_calls"] == 0:
            st.caption(
                "No token-usage metadata has been reported by the LLM provider yet for this run — "
                "this fills in once an agent step with usable token counts completes."
            )
            return

        est_cost = (
            summary["total_input"] / 1_000_000 * DEFAULT_PRICE_PER_MILLION_INPUT
            + summary["total_output"] / 1_000_000 * DEFAULT_PRICE_PER_MILLION_OUTPUT
        )

        col1, col2, col3 = st.columns(3)
        col1.metric("Total tokens", f"{summary['total_tokens']:,}")
        col2.metric("Metered steps", f"{summary['metered_calls']}/{summary['total_calls']}")
        col3.metric("Est. cost", f"${est_cost:.4f}")

        st.caption(
            "Estimate only, based on illustrative pricing "
            f"(${DEFAULT_PRICE_PER_MILLION_INPUT:.2f}/1M input, ${DEFAULT_PRICE_PER_MILLION_OUTPUT:.2f}/1M output tokens) — "
            "not your actual bill. Update the constants in app/cost_panel.py to match your model's real rate."
        )

        st.markdown("**By agent**")
        rows = [
            {
                "Agent": agent,
                "Calls": data["calls"],
                "Input tokens": data["input_tokens"],
                "Output tokens": data["output_tokens"],
                "Total tokens": data["total_tokens"],
            }
            for agent, data in sorted(summary["per_agent"].items(), key=lambda kv: -kv[1]["total_tokens"])
        ]
        st.dataframe(rows, use_container_width=True, hide_index=True)
