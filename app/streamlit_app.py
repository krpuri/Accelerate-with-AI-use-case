"""IDAMP Streamlit control surface.

This module is the human-facing entry point for the workflow application. It guides users
through the full Intent-Driven Agentic Medallion pipeline in five phases:
1) upload data and business intent,
2) review/approve Bronze STTM,
3) review/approve Silver STTM,
4) review/approve Gold STTM,
5) view and download the generated executive report.

What this module does:
- Captures user intent and uploaded CSV files.
- Persists files to the landing zone for agents.
- Invokes orchestrator checkpoints between HITL approvals.
- Renders run progress and audit events for explainability.
- Displays final HTML report output.
"""

import sys
import json
import html
from textwrap import dedent
from pathlib import Path

# Add project root (for core/agents packages) and this script's own
# directory (for the sibling app/* component modules below) to sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import streamlit as st
import pandas as pd
from core.config import LANDING_DIR, STTM_DIR
from core.audit import AuditLogger
from agents.orchestrator import (
    run_until_bronze_sttm,
    run_bronze_to_silver_sttm,
    run_silver_to_gold_sttm,
    run_gold_and_report,
)

from branding import BRAND, render_brand_header
from progress import render_progress_banner
from audit_panel import render_audit_trail_panel
from cost_panel import render_cost_panel
from sttm_editor import SELECTION_COL, _prepare_sttm_editor_df, _extract_selected_rows

st.set_page_config(
    page_title="IDAMP - Intent-Driven Agentic Medallion Pipeline",
    page_icon="🏗️",
    layout="wide",
)

st.markdown(
    """
    <style>
        .stApp {
            background: #ffffff !important;
            color: #111827 !important;
        }
        .block-container {
            background: #ffffff !important;
            padding-top: 1rem;
            padding-bottom: 2rem;
        }
        body, html {
            background: #ffffff !important;
            color: #111827 !important;
        }
        div[data-testid="stVerticalBlock"] > div {
            background: transparent;
        }
        .stApp header {
            background: transparent !important;
            box-shadow: none !important;
        }
        div[data-testid="stExpander"] {
            background: #ffffff;
            border: 1px solid rgba(134, 188, 37, 0.25);
            border-radius: 12px;
        }
        div[data-testid="stExpander"] summary {
            color: #111827;
            font-weight: 600;
        }
        label[data-testid="stWidgetLabel"],
        .stWidgetLabel,
        .stMarkdown,
        p, span, div, textarea, input, button {
            color: #111827 !important;
        }
        .stButton > button,
        .stDownloadButton > button,
        button[kind="secondary"],
        button[kind="primary"],
        [data-testid="stBaseButton-secondary"],
        [data-testid="stBaseButton-primary"] {
            background: #ffffff !important;
            color: #111827 !important;
            border: 1px solid rgba(134, 188, 37, 0.7) !important;
            border-radius: 10px !important;
            box-shadow: 0 4px 12px rgba(17, 24, 39, 0.06) !important;
            font-weight: 600 !important;
        }
        .stButton > button:hover,
        .stDownloadButton > button:hover,
        button[kind="secondary"]:hover,
        [data-testid="stBaseButton-secondary"]:hover {
            background: #f7faf4 !important;
            border-color: #86BC25 !important;
            color: #111827 !important;
        }
        .stButton > button[kind="primary"],
        .stDownloadButton > button[kind="primary"],
        button[kind="primary"] {
            background: linear-gradient(135deg, #86BC25 0%, #86EB22 100%) !important;
            color: #000000 !important;
            border: none !important;
        }
        .stButton > button[kind="primary"]:hover,
        .stDownloadButton > button[kind="primary"]:hover,
        button[kind="primary"]:hover {
            background: linear-gradient(135deg, #7bb222 0%, #7ce218 100%) !important;
            color: #000000 !important;
        }
        .stTextInput input,
        .stTextArea textarea,
        .stSelectbox select,
        .stMultiSelect select,
        .stNumberInput input,
        .stFileUploader > div,
        [data-testid="stFileUploaderDropzone"],
        [data-testid="stFileUploaderDropzone"] *,
        [data-testid="stBaseFileUploader"] {
            background: #ffffff !important;
            color: #111827 !important;
            border: 1px solid rgba(17, 24, 39, 0.12) !important;
            border-radius: 8px !important;
            box-shadow: none !important;
        }
        [data-testid="stFileUploaderDropzone"] {
            padding: 0.45rem 0.6rem !important;
        }
        [data-testid="stFileUploaderDropzone"] .uploadFileName,
        [data-testid="stFileUploaderDropzone"] div,
        [data-testid="stFileUploaderDropzone"] span,
        [data-testid="stFileUploaderDropzone"] p {
            color: #111827 !important;
            background: transparent !important;
            border: none !important;
        }
        .stDataFrame, .stTable, .stMarkdownContainer {
            background: #ffffff;
            color: #111827;
        }
        .stDataFrame .dataframe {
            background: #ffffff;
            color: #111827;
        }
        .stDataFrame .dataframe th,
        .stDataFrame .dataframe td {
            border-color: rgba(17, 24, 39, 0.08);
        }
        .stAlert {
            border-radius: 10px;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def _reset_analysis_session() -> None:
    st.session_state.phase = "upload"
    st.session_state.pipeline_state = None
    st.session_state.current_run_id = ""


render_brand_header()
st.title("IDAMP - Intent-Driven Agentic Medallion Pipeline")
st.caption("Bronze → Silver → Gold, with human approval at every checkpoint.")
st.markdown("Upload CSV datasets and describe your analytical goal. The multi-agent system will process data through Bronze → Silver → Gold layers with HITL approval at each stage.")

# Initialize session state
if "pipeline_state" not in st.session_state:
    st.session_state.pipeline_state = None
if "phase" not in st.session_state:
    st.session_state.phase = "upload"
if "current_run_id" not in st.session_state:
    st.session_state.current_run_id = ""
if "report_complete" not in st.session_state:
    st.session_state.report_complete = False

if st.session_state.pipeline_state and st.session_state.pipeline_state.get("run_id"):
    st.session_state.current_run_id = st.session_state.pipeline_state["run_id"]

render_progress_banner(
    st.session_state.phase,
    st.session_state.pipeline_state,
    st.session_state.get("report_complete", False),
)

main_col, audit_col = st.columns([3.4, 1.4], gap="large")

with audit_col:
    render_audit_trail_panel()
    render_cost_panel(st.session_state.get("current_run_id", ""))

with main_col:
    # ========== PHASE 1: UPLOAD & INTENT ==========
    if st.session_state.phase == "upload":
        st.header("📤 Phase 1: Upload Data & Define Intent")

        with st.expander("ℹ️ How it works — the 5 phases", expanded=False):
            st.markdown(
                """
1. **Upload & Intent** — Upload one or more CSV files and describe the business question you want answered. The system profiles your data and drafts a Bronze STTM (Source-to-Target Mapping).
2. **Bronze STTM Review** — Review and approve/edit the proposed raw-ingestion rules. Approving runs the Bronze layer and drafts the Silver STTM.
3. **Silver STTM Review** — Review and approve the cleansing/standardization rules. Approving runs the Silver layer and drafts the Gold STTM.
4. **Gold STTM Review** — Review and approve the final business aggregation rules. Approving runs the Gold layer.
5. **Executive Report** — The system answers your original question with SQL-backed analysis and renders an interactive HTML report you can view inline or download.

You approve the transformation logic at each checkpoint (Bronze, Silver, Gold) before the agents proceed — nothing runs on your data without a human-in-the-loop review.
                """
            )

        uploaded_files = st.file_uploader(
            "Upload CSV files",
            type=["csv"],
            accept_multiple_files=True,
        )

        business_intent = st.text_area(
            "Business Intent / Question",
            placeholder="What is the inference you are trying to draw from the uploaded data?",
            height=100,
        )

        if st.button("🚀 Start Workflow", disabled=not (uploaded_files and business_intent)):
            # Persist uploads before orchestration so all agents use stable file paths.
            saved_paths = []
            for uf in uploaded_files:
                if uf is None:
                    st.error("One of the uploaded files is invalid.")
                    st.stop()
                save_path = str(LANDING_DIR / uf.name)
                try:
                    with open(save_path, "wb") as f:
                        f.write(uf.getbuffer())
                    saved_paths.append(save_path)
                except Exception as e:
                    st.error(f"Failed to save {uf.name}: {str(e)}")
                    st.stop()

            with st.spinner("🔍 Profiling data and generating Bronze STTM..."):
                try:
                    # Transition: capture intent and produce first draft STTM for Bronze review.
                    result = run_until_bronze_sttm(saved_paths, business_intent)
                    st.session_state.pipeline_state = result
                    st.session_state.current_run_id = result.get("run_id", "")
                    if result.get("error"):
                        st.error(f"❌ Error: {result['error']}")
                    else:
                        st.session_state.phase = "bronze_sttm"
                        st.rerun()
                except Exception as e:
                    st.error(f"Pipeline failed: {str(e)}")
                    import traceback
                    st.write(traceback.format_exc())


    # ========== PHASE 2: BRONZE STTM REVIEW ==========
    elif st.session_state.phase == "bronze_sttm":
        st.header("🥉 Phase 2: Review Bronze Layer STTM")
        state = st.session_state.pipeline_state

        st.info("**Bronze Layer**: Raw data ingestion with metadata columns. Review and approve transformations below.")

        sttm_path = state.get("sttm_bronze_path", "")
        if sttm_path and Path(sttm_path).exists():
            try:
                df = pd.read_csv(sttm_path)
            except pd.errors.EmptyDataError:
                st.error("Bronze STTM file is empty — the LLM did not produce parseable output. Re-run Phase 1 to regenerate.")
                st.stop()
            if df.empty:
                st.error("Bronze STTM has no rows — the LLM did not produce parseable output. Re-run Phase 1 to regenerate.")
                st.stop()
            editor_df = _prepare_sttm_editor_df(df)

            st.write(f"**Total Transformations:** {len(df)}")

            # Editable STTM table
            edited_df = st.data_editor(
                editor_df,
                use_container_width=True,
                num_rows="fixed",
                hide_index=True,
                column_config={
                    SELECTION_COL: st.column_config.CheckboxColumn("", default=True),
                    "transformation_logic": st.column_config.TextColumn("Transformation Logic", width="large"),
                },
                key="bronze_sttm_editor",
                height=500
            )

            selected_df = _extract_selected_rows(edited_df)

            if selected_df.empty:
                st.warning("Select at least one row to continue.")

            if st.button("✅ Approve & Continue", type="primary", use_container_width=True, disabled=selected_df.empty):
                # Save edited STTM
                selected_df.to_csv(sttm_path, index=False)

                with st.spinner("⚙️ Executing Bronze layer and generating Silver STTM..."):
                    # Transition: approved Bronze STTM triggers Bronze execution and Silver STTM drafting.
                    result = run_bronze_to_silver_sttm(state)
                    st.session_state.pipeline_state = result
                    st.session_state.current_run_id = result.get("run_id", st.session_state.current_run_id)
                    if result.get("error"):
                        st.error(f"❌ Error: {result['error']}")
                    else:
                        st.session_state.phase = "silver_sttm"
                        st.rerun()
        else:
            st.error("Bronze STTM file not found.")


    # ========== PHASE 3: SILVER STTM REVIEW ==========
    elif st.session_state.phase == "silver_sttm":
        st.header("🥈 Phase 3: Review Silver Layer STTM")
        state = st.session_state.pipeline_state

        st.info("**Silver Layer**: Data cleansing and standardization. Review transformations below.")

        sttm_path = state.get("sttm_silver_path", "")
        if sttm_path and Path(sttm_path).exists():
            try:
                df = pd.read_csv(sttm_path)
            except pd.errors.EmptyDataError:
                st.error("Silver STTM file is empty — the LLM did not produce parseable output. Re-run Phase 2 to regenerate.")
                st.stop()
            if df.empty:
                st.error("Silver STTM has no rows — the LLM did not produce parseable output. Re-run Phase 2 to regenerate.")
                st.stop()
            editor_df = _prepare_sttm_editor_df(df)

            st.write(f"**Total Transformations:** {len(df)}")

            edited_df = st.data_editor(
                editor_df,
                use_container_width=True,
                num_rows="fixed",
                hide_index=True,
                column_config={
                    SELECTION_COL: st.column_config.CheckboxColumn("", default=True),
                    "transformation_logic": st.column_config.TextColumn("Transformation Logic", width="large"),
                },
                key="silver_sttm_editor",
                height=500
            )

            selected_df = _extract_selected_rows(edited_df)

            if selected_df.empty:
                st.warning("Select at least one row to continue.")

            if st.button("✅ Approve & Continue", type="primary", use_container_width=True, disabled=selected_df.empty):
                selected_df.to_csv(sttm_path, index=False)

                with st.spinner("⚙️ Executing Silver layer and generating Gold STTM..."):
                    # Transition: approved Silver STTM triggers Silver execution and Gold STTM drafting.
                    result = run_silver_to_gold_sttm(state)
                    st.session_state.pipeline_state = result
                    st.session_state.current_run_id = result.get("run_id", st.session_state.current_run_id)
                    if result.get("error"):
                        st.error(f"❌ Error: {result['error']}")
                    else:
                        st.session_state.phase = "gold_sttm"
                        st.rerun()
        else:
            st.error("Silver STTM file not found.")


    # ========== PHASE 4: GOLD STTM REVIEW ==========
    elif st.session_state.phase == "gold_sttm":
        st.header("🥇 Phase 4: Review Gold Layer STTM")
        state = st.session_state.pipeline_state

        st.info("**Gold Layer**: Business aggregations and analytics. Review final transformations below.")

        sttm_path = state.get("sttm_gold_path", "")
        if sttm_path and Path(sttm_path).exists():
            try:
                df = pd.read_csv(sttm_path)
            except pd.errors.EmptyDataError:
                st.error("Gold STTM file is empty — the LLM did not produce parseable output. Re-run Phase 3 to regenerate.")
                st.stop()
            if df.empty:
                st.error("Gold STTM has no rows — the LLM did not produce parseable output. Re-run Phase 3 to regenerate.")
                st.stop()
            editor_df = _prepare_sttm_editor_df(df)

            st.write(f"**Total Transformations:** {len(df)}")

            edited_df = st.data_editor(
                editor_df,
                use_container_width=True,
                num_rows="fixed",
                hide_index=True,
                column_config={
                    SELECTION_COL: st.column_config.CheckboxColumn("", default=True),
                    "transformation_logic": st.column_config.TextColumn("Transformation Logic", width="large"),
                },
                key="gold_sttm_editor",
                height=500
            )

            selected_df = _extract_selected_rows(edited_df)

            if selected_df.empty:
                st.warning("Select at least one row to continue.")

            if st.button("✅ Approve & Execute", type="primary", use_container_width=True, disabled=selected_df.empty):
                selected_df.to_csv(sttm_path, index=False)

                with st.spinner("⚙️ Executing Gold layer and generating report..."):
                    # Transition: final approval executes Gold and starts report synthesis.
                    result = run_gold_and_report(state)
                    st.session_state.pipeline_state = result
                    st.session_state.current_run_id = result.get("run_id", st.session_state.current_run_id)
                    if result.get("error"):
                        st.error(f"❌ Error: {result['error']}")
                    else:
                        st.session_state.phase = "report"
                        st.rerun()
        else:
            st.error("Gold STTM file not found.")


    # ========== PHASE 5: REPORT ==========
    elif st.session_state.phase == "report":
        st.header("📊 Phase 5: Executive Report")
        state = st.session_state.pipeline_state
        st.session_state.report_complete = True

        report_path = state.get("report_path", "")
        if report_path and Path(report_path).exists():
            # Render final artifact inline so users can inspect narrative + evidence before download.
            with open(report_path, "r", encoding="utf-8") as f:
                report_html = f.read()
            st.components.v1.html(report_html, height=2000, scrolling=True)

            col1, col2 = st.columns([1, 1])
            with col1:
                if st.button("📥 Download Report"):
                    with open(report_path, "rb") as f:
                        st.download_button(
                            label="Download HTML Report",
                            data=f.read(),
                            file_name="report.html",
                            mime="text/html"
                        )

            with col2:
                if st.button("🔄 Start New Analysis"):
                    st.session_state.report_complete = False
                    _reset_analysis_session()
                    st.rerun()
        else:
            st.error("Report file not found. Please check the pipeline execution.")

st.markdown(
    f"""
    <div style="margin-top:2.5rem;padding-top:0.9rem;border-top:1px solid rgba(134,188,37,0.25);
                text-align:center;color:{BRAND['text_muted']};font-size:0.78rem;">
        Deloitte<span style="color:{BRAND['green_bright']};">.</span>
        &nbsp;IDAMP &middot; Intent-Driven Agentic Medallion Pipeline &middot;
        <span style="font-style:italic;">Together makes progress</span>
    </div>
    """,
    unsafe_allow_html=True,
)

