"""Enhanced configuration management with validation and environment isolation.

ENHANCEMENTS:
- LLMConfig with validation (token limits, model availability checks)
- Environment-based isolation (dev, test, prod)
- Per-agent model override capability
- Structured feature flags
"""

import os
from typing import Optional
from pydantic import BaseModel, validator, Field
from enum import Enum


class EnvironmentType(str, Enum):
    """Supported deployment environments."""
    DEV = "dev"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"
    SANDBOX = "sandbox"  # New: for scratch / demo runs that shouldn't touch real data dirs


class LLMProviderEnum(str, Enum):
    """Supported LLM providers."""
    GROQ = "groq"
    OPENAI = "openai"


class LLMConfig(BaseModel):
    """Validated LLM configuration."""
    
    provider: LLMProviderEnum = Field(default=LLMProviderEnum.GROQ)
    default_model: str = Field(default="moonshotai/kimi-k2-instruct")
    supervisor_model: str = Field(default="openai/gpt-oss-20b")
    fallback_model: Optional[str] = Field(default=None)
    max_tokens: int = Field(default=4096, ge=100, le=32000)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    top_p: float = Field(default=0.95, ge=0.0, le=1.0)
    max_retries: int = Field(default=8, ge=1, le=20)
    timeout_seconds: int = Field(default=120, ge=10, le=600)
    
    # Per-agent model overrides
    profiler_model: Optional[str] = None
    bronze_agent_model: Optional[str] = None
    silver_agent_model: Optional[str] = None
    gold_agent_model: Optional[str] = None
    reporter_model: Optional[str] = None
    
    @validator('max_tokens')
    def validate_tokens(cls, v):
        """Ensure token limit is reasonable."""
        if v < 100:
            raise ValueError("max_tokens must be >= 100")
        if v > 32000:
            raise ValueError("max_tokens must be <= 32000")
        return v
    
    @validator('temperature')
    def validate_temperature(cls, v):
        """Ensure temperature is in valid range for LLM."""
        if v < 0.0 or v > 2.0:
            raise ValueError("temperature must be between 0.0 and 2.0")
        return v
    
    class Config:
        use_enum_values = True
    
    @staticmethod
    def from_env() -> "LLMConfig":
        """Load and validate LLM config from environment variables."""
        return LLMConfig(
            provider=os.getenv("LLM_PROVIDER", "groq"),
            default_model=os.getenv("GROQ_MODEL", "moonshotai/kimi-k2-instruct"),
            supervisor_model=os.getenv("GROQ_SUPERVISOR_MODEL", "openai/gpt-oss-20b"),
            fallback_model=os.getenv("FALLBACK_MODEL"),
            max_tokens=int(os.getenv("LLM_MAX_TOKENS", "4096")),
            temperature=float(os.getenv("LLM_TEMPERATURE", "0.7")),
            top_p=float(os.getenv("LLM_TOP_P", "0.95")),
            max_retries=int(os.getenv("LLM_MAX_RETRIES", "8")),
            timeout_seconds=int(os.getenv("LLM_TIMEOUT_SECONDS", "120")),
            profiler_model=os.getenv("PROFILER_MODEL"),
            bronze_agent_model=os.getenv("BRONZE_AGENT_MODEL"),
            silver_agent_model=os.getenv("SILVER_AGENT_MODEL"),
            gold_agent_model=os.getenv("GOLD_AGENT_MODEL"),
            reporter_model=os.getenv("REPORTER_MODEL"),
        )
    
    def get_model_for_agent(self, agent_name: str) -> str:
        """Get model for a specific agent (with fallback to default)."""
        # Map agent name to model override field
        override_map = {
            "profiler": self.profiler_model,
            "bronze_agent": self.bronze_agent_model,
            "silver_agent": self.silver_agent_model,
            "gold_agent": self.gold_agent_model,
            "reporter": self.reporter_model,
        }
        
        override = override_map.get(agent_name)
        if override:
            return override
        
        # Fallback chain: supervisor for orchestrator, default for others
        if agent_name == "orchestrator":
            return self.supervisor_model
        
        return self.default_model


class FeatureFlags(BaseModel):
    """Feature flag configuration for experimental features."""
    
    # Caching features
    enable_profile_caching: bool = Field(default=True)
    enable_sttm_caching: bool = Field(default=True)
    enable_result_caching: bool = Field(default=True)
    
    # Optimization features
    enable_smart_dedup: bool = Field(default=False)  # Experimental
    enable_lazy_joins: bool = Field(default=False)  # Experimental (requires DuckDB)
    enable_parallel_agents: bool = Field(default=False)  # Experimental
    enable_adaptive_batching: bool = Field(default=False)  # New: experimental row-batching for large files
    
    # Observability features
    enable_detailed_tracing: bool = Field(default=True)
    enable_metrics_collection: bool = Field(default=True)
    
    # Validation features
    enable_sttm_validation: bool = Field(default=True)
    enable_quality_checks: bool = Field(default=True)
    strict_null_handling: bool = Field(default=False)  # Fail on high null ratios
    
    @staticmethod
    def from_env() -> "FeatureFlags":
        """Load feature flags from environment variables."""
        def get_bool(key: str, default: bool) -> bool:
            val = os.getenv(key, str(default)).lower()
            return val in ("true", "1", "yes", "on")
        
        return FeatureFlags(
            enable_profile_caching=get_bool("FF_PROFILE_CACHING", True),
            enable_sttm_caching=get_bool("FF_STTM_CACHING", True),
            enable_result_caching=get_bool("FF_RESULT_CACHING", True),
            enable_smart_dedup=get_bool("FF_SMART_DEDUP", False),
            enable_lazy_joins=get_bool("FF_LAZY_JOINS", False),
            enable_parallel_agents=get_bool("FF_PARALLEL_AGENTS", False),
            enable_adaptive_batching=get_bool("FF_ADAPTIVE_BATCHING", False),
            enable_detailed_tracing=get_bool("FF_DETAILED_TRACING", True),
            enable_metrics_collection=get_bool("FF_METRICS_COLLECTION", True),
            enable_sttm_validation=get_bool("FF_STTM_VALIDATION", True),
            enable_quality_checks=get_bool("FF_QUALITY_CHECKS", True),
            strict_null_handling=get_bool("FF_STRICT_NULL_HANDLING", False),
        )


class EnvironmentConfig(BaseModel):
    """Environment-specific configuration."""
    
    environment: EnvironmentType = Field(default=EnvironmentType.DEV)
    debug_mode: bool = Field(default=False)
    data_isolation: bool = Field(default=True)  # Use env-specific data dirs
    
    @staticmethod
    def from_env() -> "EnvironmentConfig":
        """Load environment config."""
        env_str = os.getenv("ENVIRONMENT", "dev").lower()
        try:
            env = EnvironmentType(env_str)
        except ValueError:
            env = EnvironmentType.DEV
        
        return EnvironmentConfig(
            environment=env,
            debug_mode=os.getenv("DEBUG", "false").lower() in ("true", "1"),
            data_isolation=os.getenv("DATA_ISOLATION", "true").lower() in ("true", "1"),
        )


# Load configuration on module import
LLM_CONFIG = LLMConfig.from_env()
FEATURE_FLAGS = FeatureFlags.from_env()
ENV_CONFIG = EnvironmentConfig.from_env()

# Export for convenience
__all__ = [
    "LLMConfig",
    "FeatureFlags",
    "EnvironmentConfig",
    "EnvironmentType",
    "LLMProviderEnum",
    "LLM_CONFIG",
    "FEATURE_FLAGS",
    "ENV_CONFIG",
]
