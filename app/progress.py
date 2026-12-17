"""Workflow progress stepper for the Streamlit UI.

Renders the sticky 8-step progress banner shown at the top of every phase.
Split out of streamlit_app.py since it's a self-contained visual component
with no dependency on the rest of the page's session state beyond the
phase name and pipeline state dict passed in as arguments.
"""

from pathlib import Path

import streamlit as st

PROGRESS_STEPS = [
    ("upload", "Upload & Intent"),
    ("bronze_sttm", "Bronze STTM Review"),
    ("bronze_load", "Bronze Layer Load"),
    ("silver_sttm", "Silver STTM Review"),
    ("silver_load", "Silver Layer Load"),
    ("gold_sttm", "Gold STTM Review"),
    ("gold_load", "Gold Layer Load"),
    ("report", "Executive Report"),
]


def render_progress_banner(current_phase: str, state: dict | None = None, report_complete: bool = False) -> None:
    # Convert logical workflow phase into a visual stepper state for the application UI.
    phase_to_index = {phase: index for index, (phase, _) in enumerate(PROGRESS_STEPS)}
    current_index = phase_to_index.get(current_phase, 0)

    # Mark report as complete as soon as a report path is present (or an explicit completion flag is set).
    report_path = (state or {}).get("report_path", "")
    report_exists = bool(report_path) and Path(str(report_path)).exists()
    if current_phase == "report" and (report_complete or report_exists):
        current_index += 1

    banner_parts = [
        "<style>"
        ".dgs-progress-shell {"
        "position: sticky;"
        "top: 0;"
        "z-index: 1000;"
        "padding: 0.35rem 0 1rem 0;"
        "background: linear-gradient(180deg, rgba(255, 255, 255, 0.98) 0%, rgba(246, 248, 250, 0.92) 85%, rgba(255, 255, 255, 0) 100%);"
        "backdrop-filter: blur(10px);"
        "}"
        ".dgs-progress {"
        "display: flex;"
        "align-items: flex-start;"
        "justify-content: center;"
        "gap: 0;"
        "width: 100%;"
        "padding: 1rem 1.25rem 0.25rem 1.25rem;"
        "border: 1px solid rgba(134, 188, 37, 0.28);"
        "border-radius: 18px;"
        "background: linear-gradient(135deg, #ffffff 0%, #f5f7f9 100%);"
        "box-shadow: 0 18px 40px rgba(17, 24, 39, 0.08);"
        "}"
        ".dgs-progress-step {"
        "flex: 1 1 0;"
        "min-width: 0;"
        "display: flex;"
        "flex-direction: column;"
        "align-items: center;"
        "text-align: center;"
        "position: relative;"
        "}"
        ".dgs-progress-step:not(:last-child)::after {"
        "content: '';"
        "position: absolute;"
        "top: 1.1rem;"
        "left: calc(50% + 1.35rem);"
        "width: calc(100% - 2.7rem);"
        "height: 4px;"
        "border-radius: 999px;"
        "background: rgba(120, 120, 120, 0.35);"
        "}"
        ".dgs-progress-step.is-complete:not(:last-child)::after {"
        "background: linear-gradient(90deg, #86BC25 0%, #86EB22 100%);"
        "}"
        ".dgs-progress-step.is-current:not(:last-child)::after {"
        "background: linear-gradient(90deg, #00A3E0 0%, rgba(120, 120, 120, 0.35) 100%);"
        "}"
        ".dgs-progress-node {"
        "width: 2.7rem;"
        "height: 2.7rem;"
        "border-radius: 999px;"
        "display: flex;"
        "align-items: center;"
        "justify-content: center;"
        "font-size: 1rem;"
        "font-weight: 700;"
        "border: 3px solid rgba(134, 188, 37, 0.4);"
        "background: #ffffff;"
        "color: #111827;"
        "position: relative;"
        "z-index: 1;"
        "box-sizing: border-box;"
        "}"
        ".dgs-progress-step.is-complete .dgs-progress-node {"
        "background: linear-gradient(135deg, #5c8a1a 0%, #86BC25 100%);"
        "border-color: rgba(134, 235, 34, 0.6);"
        "color: #000000;"
        "box-shadow: 0 0 0 8px rgba(134, 188, 37, 0.14);"
        "}"
        ".dgs-progress-step.is-current .dgs-progress-node {"
        "background: linear-gradient(135deg, #00A3E0 0%, #3fc3ec 100%);"
        "border-color: rgba(0, 163, 224, 0.7);"
        "color: #000000;"
        "box-shadow: 0 0 0 8px rgba(0, 163, 224, 0.16);"
        "}"
        ".dgs-progress-label {"
        "margin-top: 0.75rem;"
        "font-size: 0.92rem;"
        "line-height: 1.25;"
        "color: #4B5563;"
        "font-weight: 600;"
        "max-width: 9rem;"
        "}"
        ".dgs-progress-step.is-current .dgs-progress-label {"
        "color: #0f5f82;"
        "}"
        ".dgs-progress-step.is-complete .dgs-progress-label {"
        "color: #3e6b12;"
        "}"
        "@media (max-width: 900px) {"
        ".dgs-progress {"
        "overflow-x: auto;"
        "justify-content: flex-start;"
        "}"
        ".dgs-progress-step {"
        "min-width: 140px;"
        "}"
        "}"
        "</style>"
        "<div class='dgs-progress-shell'><div class='dgs-progress'>"
    ]

    for index, (_, label) in enumerate(PROGRESS_STEPS):
        if index < current_index:
            status_class = "is-complete"
            marker = "✓"
        elif index == current_index:
            status_class = "is-current"
            marker = str(index + 1)
        else:
            status_class = "is-pending"
            marker = str(index + 1)

        banner_parts.append(
            f"<div class='dgs-progress-step {status_class}'><div class='dgs-progress-node'>{marker}</div><div class='dgs-progress-label'>{label}</div></div>"
        )

    banner_parts.append("</div></div>")

    st.markdown("".join(banner_parts), unsafe_allow_html=True)
