"""Audit trail panel for the Streamlit UI.

Renders the latest-first run telemetry sidebar showing every orchestration
and agent action for the current run, with a JSON download button. Split
out of streamlit_app.py since it only depends on core.audit.AuditLogger
and st.session_state["current_run_id"] — nothing else on the page.
"""

import json
import html
from textwrap import dedent

import streamlit as st
from core.audit import AuditLogger


def _current_audit_logs() -> list[dict]:
    run_id = st.session_state.get("current_run_id", "")
    if not run_id:
        return []
    return AuditLogger(run_id).get_logs()


def _format_audit_entry(entry: dict) -> str:
    timestamp = str(entry.get("timestamp", ""))
    time_text = timestamp[11:19] if len(timestamp) >= 19 else "--:--:--"
    agent = str(entry.get("agent", "unknown"))
    action = str(entry.get("action", ""))

    rationale = entry.get("rationale") or entry.get("decision_basis") or entry.get("detail") or "No rationale captured"
    phase = entry.get("phase", "")
    status = entry.get("status", "")

    return f"[{time_text}] {agent} | {action}\nReason: {rationale}\nPhase: {phase or '-'} | Status: {status or '-'}"


_STATUS_CLASS_MAP = {
    "failed": "is-failed",
    "error": "is-failed",
    "success": "is-success",
    "completed": "is-success",
    "in_progress": "is-progress",
    "started": "is-progress",
    "running": "is-progress",
}


def _status_class(entry: dict) -> str:
    status = str(entry.get("status", "")).strip().lower()
    action = str(entry.get("action", "")).strip().lower()

    if "failed" in action or "error" in action:
        return "is-failed"
    return _STATUS_CLASS_MAP.get(status, "is-neutral")


def _render_audit_card(entry: dict, latest: bool = False) -> str:
    timestamp = str(entry.get("timestamp", ""))
    time_text = timestamp[11:19] if len(timestamp) >= 19 else "--:--:--"

    agent = html.escape(str(entry.get("agent", "unknown")))
    action = html.escape(str(entry.get("action", "")))
    rationale = html.escape(str(entry.get("rationale") or entry.get("decision_basis") or entry.get("detail") or "No rationale captured"))
    phase = html.escape(str(entry.get("phase", "-") or "-"))
    status = html.escape(str(entry.get("status", "-") or "-"))

    card_class = _status_class(entry)
    latest_badge = "<span class='dgs-audit-latest-badge'>LATEST</span>" if latest else ""

    return (
        f"<div class='dgs-audit-card {card_class}'>"
        f"<div class='dgs-audit-card-top'><span class='dgs-audit-time'>{time_text}</span>{latest_badge}</div>"
        f"<div class='dgs-audit-head'>{agent} <span class='dgs-audit-sep'>|</span> {action}</div>"
        f"<div class='dgs-audit-reason'>{rationale}</div>"
        f"<div class='dgs-audit-meta'><span>Phase: {phase}</span><span class='dgs-audit-status'>{status}</span></div>"
        "</div>"
    )


def render_audit_trail_panel() -> None:
    # Show latest-first run telemetry so users can map each UI action to agent decisions.
    st.markdown("### Audit Trail")
    st.caption("Current analysis only")

    logs = _current_audit_logs()
    if not logs:
        st.info("No audit events yet. Start the pipeline to capture orchestration and agent actions.")
        return

    latest_event = logs[-1]
    previous_events = list(reversed(logs[:-1]))

    style_block = dedent("""
    <style>
    .dgs-audit-wrap {
        width: 100%;
    }
    .dgs-audit-card {
        border: 1px solid rgba(134, 188, 37, 0.22);
        border-left-width: 5px;
        border-radius: 12px;
        padding: 0.55rem 0.65rem;
        margin-bottom: 0.5rem;
        background: linear-gradient(135deg, #ffffff 0%, #f7f9fb 100%);
        box-shadow: 0 10px 20px rgba(17, 24, 39, 0.06);
    }
    .dgs-audit-card.is-success { border-left-color: #86BC25; }
    .dgs-audit-card.is-progress { border-left-color: #00A3E0; }
    .dgs-audit-card.is-failed { border-left-color: #DA291C; }
    .dgs-audit-card.is-neutral { border-left-color: #6E6E6E; }
    .dgs-audit-card-top {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-bottom: 0.2rem;
        color: #4B5563;
        font-size: 0.74rem;
        font-weight: 700;
    }
    .dgs-audit-time {
        letter-spacing: 0.02em;
    }
    .dgs-audit-latest-badge {
        background: linear-gradient(135deg, #86BC25 0%, #86EB22 100%);
        color: #000000;
        border-radius: 999px;
        padding: 0.1rem 0.4rem;
        font-size: 0.65rem;
        font-weight: 800;
    }
    .dgs-audit-head {
        color: #111827;
        font-size: 0.84rem;
        font-weight: 700;
        line-height: 1.25;
        margin-bottom: 0.22rem;
        word-break: break-word;
    }
    .dgs-audit-sep { color: #6B7280; }
    .dgs-audit-reason {
        color: #374151;
        font-size: 0.78rem;
        line-height: 1.2;
        margin-bottom: 0.26rem;
        display: -webkit-box;
        -webkit-line-clamp: 3;
        -webkit-box-orient: vertical;
        overflow: hidden;
        word-break: break-word;
    }
    .dgs-audit-meta {
        display: flex;
        justify-content: space-between;
        gap: 0.4rem;
        color: #4B5563;
        font-size: 0.72rem;
    }
    .dgs-audit-status {
        text-transform: uppercase;
        letter-spacing: 0.03em;
        font-weight: 700;
    }
    .dgs-audit-history {
        max-height: 470px;
        overflow-y: auto;
        padding-right: 0.15rem;
        margin-top: 0.4rem;
    }
    .dgs-audit-history-empty {
        color: #9AA0A6;
        font-size: 0.78rem;
        padding: 0.35rem 0.1rem;
    }
    </style>
    """)

    previous_cards = "".join(_render_audit_card(entry) for entry in previous_events)
    if not previous_cards:
        previous_cards = "<div class='dgs-audit-history-empty'>No previous events for this run.</div>"

    panel_html = (
        style_block
        + "<div class='dgs-audit-wrap'>"
        + _render_audit_card(latest_event, latest=True)
        + f"<div class='dgs-audit-history'>{previous_cards}</div>"
        + "</div>"
    )

    st.markdown(panel_html, unsafe_allow_html=True)

    run_id = st.session_state.get("current_run_id", "current")
    st.download_button(
        "Download Audit Trail",
        data=json.dumps(logs, indent=2),
        file_name=f"audit_{run_id}.json",
        mime="application/json",
        use_container_width=True,
    )

