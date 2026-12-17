"""Core module exports — centralized access to utilities, config, and infrastructure."""

from core.config import (
    BASE_DIR,
    DATA_DIR,
    LANDING_DIR,
    PROFILES_DIR,
    STTM_DIR,
    BRONZE_DIR,
    SILVER_DIR,
    GOLD_DIR,
    REPORTS_DIR,
    AUDIT_DIR,
    GROQ_API_KEY,
    GROQ_MODEL,
    GROQ_SUPERVISOR_MODEL,
    LLM_MAX_TOKENS,
)

from core.logging_utils import StructuredLogger, get_logger
from core.audit import AuditLogger
from core.observability import AgentTrace
from core.memory import store_document, query_memory
from core.llm_retry import invoke_with_retry, invoke_and_parse_json
from core.sttm_utils import (
    normalize_sttm_columns,
    filter_sttm_for_table,
    validate_sttm_coverage,
    get_sttm_rules_for_column,
)
from core.error_handling import (
    ValidationResult,
    PipelineError,
    STTMValidationError,
    DataQualityError,
    JoinError,
    validate_sttm_schema,
    validate_parquet_schema,
    handle_graceful_degradation,
)
from core.caching import (
    ProfileCache,
    STTMCache,
    ResultCache,
    cached,
)
from core.config_enhanced import (
    LLMConfig,
    FeatureFlags,
    EnvironmentConfig,
    LLM_CONFIG,
    FEATURE_FLAGS,
    ENV_CONFIG,
)

__all__ = [
    # Config
    "BASE_DIR",
    "DATA_DIR",
    "LANDING_DIR",
    "PROFILES_DIR",
    "STTM_DIR",
    "BRONZE_DIR",
    "SILVER_DIR",
    "GOLD_DIR",
    "REPORTS_DIR",
    "AUDIT_DIR",
    "GROQ_API_KEY",
    "GROQ_MODEL",
    "GROQ_SUPERVISOR_MODEL",
    "LLM_MAX_TOKENS",
    # Logging & Auditing
    "StructuredLogger",
    "get_logger",
    "AuditLogger",
    # Observability
    "AgentTrace",
    # Memory
    "store_document",
    "query_memory",
    # LLM
    "invoke_with_retry",
    "invoke_and_parse_json",
    # STTM Utilities
    "normalize_sttm_columns",
    "filter_sttm_for_table",
    "validate_sttm_coverage",
    "get_sttm_rules_for_column",
    # Error Handling
    "ValidationResult",
    "PipelineError",
    "STTMValidationError",
    "DataQualityError",
    "JoinError",
    "validate_sttm_schema",
    "validate_parquet_schema",
    "handle_graceful_degradation",
    # Caching
    "ProfileCache",
    "STTMCache",
    "ResultCache",
    "cached",
    # Enhanced Config
    "LLMConfig",
    "FeatureFlags",
    "EnvironmentConfig",
    "LLM_CONFIG",
    "FEATURE_FLAGS",
    "ENV_CONFIG",
]
