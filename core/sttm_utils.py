"""Shared STTM utilities — consolidate column normalization and rule handling.

Eliminates duplication across silver_agent.py, gold_agent.py, and bronze_agent.py
by centralizing STTM dataframe processing.
"""

import pandas as pd
from typing import Tuple


def normalize_sttm_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Canonicalize STTM CSV column names to standard format.

    Different STTM CSVs may have column name variations (whitespace, case).
    This function maps common variants to canonical names.

    Args:
        df: DataFrame with potentially non-standard STTM column names

    Returns:
        DataFrame with canonical column names:
        - source_table, source_column
        - target_column
        - transformation_type, transformation_logic
    """
    # Strip whitespace from all column names
    df.columns = [c.strip() for c in df.columns]

    # Build case-insensitive lookup
    lower_cols = {c.lower(): c for c in df.columns}

    def find_column(col_options: list[str]) -> str | None:
        """Find first matching column (case-insensitive)."""
        for opt in col_options:
            if opt.lower() in lower_cols:
                return lower_cols[opt.lower()]
        return None

    # Map canonical names to possible variants
    canonical_mapping = {
        "source_table": ["source_table", "source table", "table", "sourcetable", "src_table", "src", "from_table"],
        "source_column": ["source_column", "source column", "source", "sourcecolumn", "src_col", "src_column"],
        "target_column": ["target_column", "target column", "target", "targetcolumn", "target_col", "tgt_col", "tgt_column"],
        "transformation_type": ["transformation_type", "transformation type", "type", "transformationtype", "tran_type", "rule_type"],
        "transformation_logic": ["transformation_logic", "transformation logic", "logic", "transformation", "tran_logic", "rule", "rule_logic"],
    }

    # Build renaming map
    col_map = {}
    for canonical, variants in canonical_mapping.items():
        found = find_column(variants)
        if found and found != canonical:
            col_map[found] = canonical

    # Apply renaming
    if col_map:
        df = df.rename(columns=col_map)

    # Fill NaN with empty strings for consistency
    df = df.fillna("")

    return df


def filter_sttm_for_table(
    sttm_df: pd.DataFrame,
    source_table: str,
) -> pd.DataFrame:
    """Filter STTM rules for a specific source table.

    Args:
        sttm_df: Full normalized STTM dataframe
        source_table: Name of source table to filter

    Returns:
        Filtered dataframe with rules for specified table
    """
    if "source_table" not in sttm_df.columns:
        return pd.DataFrame()

    # Case-insensitive match
    mask = sttm_df["source_table"].astype(str).str.lower() == source_table.lower()
    return sttm_df[mask].copy()


def validate_sttm_coverage(
    sttm_df: pd.DataFrame,
    input_files: list[str],
) -> Tuple[bool, list[str]]:
    """Validate that STTM rules cover all input files.

    Args:
        sttm_df: Normalized STTM dataframe
        input_files: List of input file paths

    Returns:
        Tuple of (is_valid, list_of_uncovered_files)
    """
    import os
    from pathlib import Path

    covered_tables = set()
    if "source_table" in sttm_df.columns:
        covered_tables = set(sttm_df["source_table"].astype(str).str.lower().unique())

    uncovered = []
    for file_path in input_files:
        # Extract table name from filename (e.g., "products.csv" -> "products"),
        # regardless of extension (csv, parquet, tsv, etc.)
        table_name = Path(file_path).stem.lower()

        if table_name not in covered_tables and "" not in covered_tables:
            # Empty source_table means "apply to all"
            uncovered.append(file_path)

    return len(uncovered) == 0, uncovered


def get_sttm_rules_for_column(
    sttm_df: pd.DataFrame,
    source_table: str,
    source_column: str,
) -> dict:
    """Extract all transformation rules for a specific column.

    Args:
        sttm_df: Normalized STTM dataframe
        source_table: Source table name
        source_column: Source column name

    Returns:
        Dictionary with transformation details:
        {
            "target_column": str,
            "transformation_type": str,
            "transformation_logic": str,
            "found": bool,
        }
    """
    rules_df = filter_sttm_for_table(sttm_df, source_table)

    # Match column (case-insensitive)
    col_mask = rules_df["source_column"].astype(str).str.lower() == source_column.lower()
    matches = rules_df[col_mask]

    if matches.empty:
        return {
            "target_column": source_column,
            "transformation_type": "identity",
            "transformation_logic": "",
            "found": False,
        }

    row = matches.iloc[0]
    return {
        "target_column": str(row.get("target_column", source_column)),
        "transformation_type": str(row.get("transformation_type", "identity")),
        "transformation_logic": str(row.get("transformation_logic", "")),
        "found": True,
    }
