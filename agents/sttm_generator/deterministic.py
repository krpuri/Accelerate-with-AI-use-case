"""Deterministic (no-LLM) STTM generation for Bronze and Silver layers.

Bronze is pure 1:1 pass-through and Silver applies fixed rule-based
cleansing derived from dtypes — neither needs LLM judgment, so both are
implemented as plain rule application here rather than routed through the
agent. Keeping them in their own module makes that "no LLM here, on
purpose" boundary explicit.
"""

import os
import pandas as pd

from core.config import STTM_DIR
from .context import _prepare_bronze_context


def _generate_bronze_sttm_deterministic(profile_path: str, run_id: str) -> str:
    """Generate Bronze STTM from profile JSON without LLM — pure pass-through, always correct.

    Bronze is mechanical: every source column maps 1:1 to same-named target column.
    No LLM judgment is needed or wanted here.
    """
    context = _prepare_bronze_context(profile_path)
    rows = []
    for tbl_name, tbl_data in context.get("datasets", context.get("tables", {})).items():
        file_path = tbl_data.get("file", "")
        for col_name in tbl_data.get("columns", {}).keys():
            rows.append({
                "source_schema": "landing",
                "source_table": tbl_name,
                "source_column": col_name,
                "target_schema": "bronze",
                "target_table": tbl_name,
                "target_column": col_name,
                "transformation_type": "Direct",
                "transformation_logic": "Pass-through",
            })
        rows.append({
            "source_schema": "landing",
            "source_table": tbl_name,
            "source_column": "",
            "target_schema": "bronze",
            "target_table": tbl_name,
            "target_column": "_load_timestamp",
            "transformation_type": "Indirect",
            "transformation_logic": "Current timestamp",
        })
        rows.append({
            "source_schema": "landing",
            "source_table": tbl_name,
            "source_column": "",
            "target_schema": "bronze",
            "target_table": tbl_name,
            "target_column": "_source_file",
            "transformation_type": "Indirect",
            "transformation_logic": file_path,
        })
    sttm_path = str(STTM_DIR / f"sttm_bronze_{run_id[:8]}.csv")
    pd.DataFrame(rows).to_csv(sttm_path, index=False)
    print(f"[STTM] Bronze STTM saved (deterministic): {sttm_path} ({len(rows)} rows)")
    return sttm_path


def _generate_silver_sttm_deterministic(bronze_output_paths: list[str], run_id: str) -> str:
    """Generate Silver STTM from Bronze parquets without LLM — rule-based cleansing.

    Rules applied per dtype:
    - _meta columns (_load_timestamp, _source_file): Direct pass-through
    - *_date* / *_time* columns: standardize to ISO 8601
    - *_id columns: pass-through cast to VARCHAR
    - string/object dtype: COALESCE null to empty string
    - numeric dtype: COALESCE null to 0
    """
    rows = []
    for bronze_path in bronze_output_paths:
        df = pd.read_parquet(bronze_path)
        filename = os.path.basename(bronze_path)
        stem = filename.replace("_bronze.parquet", "").replace(".parquet", "")
        silver_table = f"{stem}_silver"

        rows.append({
            "source_schema": "bronze",
            "source_table": filename,
            "source_column": "",
            "target_schema": "silver",
            "target_table": silver_table,
            "target_column": f"pk_{stem}_silver_id",
            "transformation_type": "Indirect",
            "transformation_logic": "Auto-generated sequential surrogate primary key starting from 1",
        })

        for col in df.columns:
            col_lower = col.lower()
            dtype = str(df[col].dtype)

            if col.startswith("_"):
                t_type = "Direct"
                logic = "Pass-through"
            elif "date" in col_lower or "time" in col_lower:
                t_type = "Indirect"
                logic = "Standardize date format to ISO 8601 (YYYY-MM-DD); retain NULL as NULL"
            elif col_lower.endswith("_id") or col_lower == "id":
                t_type = "Direct"
                logic = "Cast to VARCHAR; pass through as-is; retain NULL"
            elif dtype in ("object", "string"):
                t_type = "Indirect"
                logic = "COALESCE(column, '') — replace NULL with empty string"
            elif "int" in dtype or "float" in dtype:
                t_type = "Indirect"
                logic = "COALESCE(column, 0) — replace NULL with 0; retain numeric precision"
            else:
                t_type = "Direct"
                logic = "Pass-through"

            rows.append({
                "source_schema": "bronze",
                "source_table": filename,
                "source_column": col,
                "target_schema": "silver",
                "target_table": silver_table,
                "target_column": col,
                "transformation_type": t_type,
                "transformation_logic": logic,
            })

    sttm_path = str(STTM_DIR / f"sttm_silver_{run_id[:8]}.csv")
    pd.DataFrame(rows).to_csv(sttm_path, index=False)
    print(f"[STTM] Silver STTM saved (deterministic): {sttm_path} ({len(rows)} rows)")
    return sttm_path
