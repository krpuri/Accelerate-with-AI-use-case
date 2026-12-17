"""Helpers for the editable STTM review tables (Bronze/Silver/Gold phases).

Split out of streamlit_app.py — these are pure pandas transforms with no
Streamlit widget calls of their own, used to prep a dataframe for
st.data_editor and then extract the approved rows after editing.
"""

import pandas as pd

SELECTION_COL = "_selected_for_approval"


def _prepare_sttm_editor_df(df: pd.DataFrame) -> pd.DataFrame:
    # Add default approvals so reviewers can uncheck only rules they want to reject.
    editor_df = df.copy()
    if SELECTION_COL not in editor_df.columns:
        editor_df.insert(0, SELECTION_COL, True)
    editor_df[SELECTION_COL] = editor_df[SELECTION_COL].fillna(True).astype(bool)
    # NaN in text columns causes pandas to infer float dtype, which Streamlit
    # rejects when the column_config specifies TextColumn.
    for col in editor_df.columns:
        if col == SELECTION_COL:
            continue
        if editor_df[col].dtype == object:
            editor_df[col] = editor_df[col].fillna("").astype(str)
        elif pd.api.types.is_float_dtype(editor_df[col]) and editor_df[col].isna().all():
            editor_df[col] = editor_df[col].fillna("").astype(str)
    return editor_df


def _extract_selected_rows(edited_df: pd.DataFrame) -> pd.DataFrame:
    # Keep only approved rows; this becomes the STTM passed to the next execution phase.
    if SELECTION_COL not in edited_df.columns:
        return edited_df.copy()
    return edited_df[edited_df[SELECTION_COL]].drop(columns=[SELECTION_COL], errors="ignore")
