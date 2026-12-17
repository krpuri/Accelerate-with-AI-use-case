"""Enhanced error handling and validation utilities.

Provides standardized error handling patterns, validation schemas, and
graceful fallback strategies across the pipeline.
"""

from typing import Optional, Any, TypeVar, Callable
from functools import wraps
import json
from pydantic import BaseModel, validator, ValidationError

T = TypeVar("T")


class ValidationResult(BaseModel):
    """Standard validation result schema."""
    is_valid: bool
    errors: list[str]
    warnings: list[str]
    metadata: dict = {}


def validate_sttm_schema(sttm_dict: dict) -> ValidationResult:
    """Validate STTM dictionary against expected schema.
    
    ENHANCEMENT: Validates critical fields before processing to catch
    malformed STTM early with clear error messages.
    
    Expected keys:
    - source_table, source_column
    - target_column
    - transformation_type, transformation_logic
    """
    errors = []
    warnings = []
    
    required_fields = ["source_table", "source_column", "target_column", "transformation_type"]
    for field in required_fields:
        if field not in sttm_dict or not sttm_dict[field]:
            errors.append(f"Missing required field: {field}")
    
    known_types = {
        "identity", "rename", "cast", "fill", "drop", "aggregate", "join", "extract",
        "direct", "indirect", "passthrough", "custom",
    }
    if str(sttm_dict.get("transformation_type", "")).lower() not in known_types:
        warnings.append(f"Unknown transformation_type: {sttm_dict.get('transformation_type')}")
    
    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        metadata={"fields_present": list(sttm_dict.keys())},
    )


def validate_parquet_schema(
    df,  # pandas DataFrame
    required_columns: list[str],
    min_rows: int = 0,
) -> ValidationResult:
    """Validate Parquet dataframe has required columns and minimum rows.
    
    Args:
        df: pandas DataFrame to validate
        required_columns: List of column names that must exist
        min_rows: Minimum row count required
    """
    errors = []
    warnings = []
    
    missing_cols = [col for col in required_columns if col not in df.columns]
    if missing_cols:
        errors.append(f"Missing columns: {missing_cols}")
    
    if df.shape[0] < min_rows:
        errors.append(f"Insufficient rows: {df.shape[0]} < {min_rows}")
    
    # Warning for high null ratio
    for col in required_columns:
        if col in df.columns:
            null_ratio = df[col].isnull().sum() / len(df)
            if null_ratio > 0.5:
                warnings.append(f"High null ratio in {col}: {null_ratio:.1%}")
    
    return ValidationResult(
        is_valid=len(errors) == 0,
        errors=errors,
        warnings=warnings,
        metadata={
            "shape": df.shape,
            "dtypes": dict(df.dtypes),
        },
    )


class PipelineError(Exception):
    """Base exception for pipeline errors with correlation tracking."""
    
    def __init__(
        self,
        message: str,
        error_code: str,
        run_id: Optional[str] = None,
        phase: Optional[str] = None,
        context: Optional[dict] = None,
    ):
        self.message = message
        self.error_code = error_code
        self.run_id = run_id
        self.phase = phase
        self.context = context or {}
        super().__init__(self.format_message())
    
    def format_message(self) -> str:
        """Format error with all context for logging."""
        parts = [f"[{self.error_code}]", self.message]
        if self.run_id:
            parts.append(f"run_id={self.run_id}")
        if self.phase:
            parts.append(f"phase={self.phase}")
        return " | ".join(parts)
    
    def to_dict(self) -> dict:
        """Convert to structured dict for audit logging."""
        return {
            "error_code": self.error_code,
            "message": self.message,
            "run_id": self.run_id,
            "phase": self.phase,
            "context": self.context,
        }


class STTMValidationError(PipelineError):
    """STTM rule validation or coverage failure."""
    pass


class DataQualityError(PipelineError):
    """Data quality check failure (null handling, cardinality, types)."""
    pass


class JoinError(PipelineError):
    """Join operation failed or produced invalid results."""
    pass


def handle_graceful_degradation(
    primary_func: Callable[..., T],
    fallback_func: Callable[..., T],
    run_id: str = "unknown",
    log_warnings: bool = True,
) -> Callable[..., T]:
    """Decorator for graceful fallback on exceptions.
    
    ENHANCEMENT: Allows agents to continue with degraded functionality
    instead of crashing.
    
    Args:
        primary_func: Main implementation
        fallback_func: Fallback implementation if primary fails
        run_id: Run ID for logging
        log_warnings: Whether to log fallback events
    
    Returns:
        Decorated function that uses fallback on exception
    
    Example:
        @handle_graceful_degradation(
            primary_func=use_chromadb_memory,
            fallback_func=use_local_cache,
            run_id=run_id,
        )
        def get_cached_profile(profile_id):
            pass
    """
    @wraps(primary_func)
    def wrapper(*args, **kwargs):
        try:
            return primary_func(*args, **kwargs)
        except Exception as e:
            if log_warnings:
                from core.logging_utils import StructuredLogger
                logger = StructuredLogger("graceful_degradation", run_id)
                logger.warn(
                    "primary_func_failed_using_fallback",
                    message=f"{primary_func.__name__} failed: {str(e)}",
                    error_type=type(e).__name__,
                    fallback_func=fallback_func.__name__,
                )
            return fallback_func(*args, **kwargs)
    
    return wrapper
