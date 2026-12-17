"""Caching utilities for profiles, STTM rules, and query results.

ENHANCEMENT: Reduces redundant computation (profile analysis, STTM generation)
and expensive I/O operations (repeated CSV parsing).
"""

import json
import hashlib
import pickle
from pathlib import Path
from typing import Optional, Any, TypeVar, Callable
from datetime import datetime, timedelta

from core.config import DATA_DIR

# Cache directories
CACHE_DIR = DATA_DIR / ".cache"
PROFILE_CACHE_DIR = CACHE_DIR / "profiles"
RESULT_CACHE_DIR = CACHE_DIR / "results"

# Create cache dirs
for d in [CACHE_DIR, PROFILE_CACHE_DIR, RESULT_CACHE_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# Single source of truth for the default cache lifetime, instead of the
# literal `24` being repeated in every class below.
DEFAULT_TTL_HOURS = 24

T = TypeVar("T")


class CacheEntry:
    """Represents a cached value with TTL and metadata."""
    
    def __init__(self, value: Any, ttl_hours: int = DEFAULT_TTL_HOURS):
        self.value = value
        self.created_at = datetime.now()
        self.ttl_hours = ttl_hours
    
    def is_expired(self) -> bool:
        """Check if cache entry has expired."""
        expiry_time = self.created_at + timedelta(hours=self.ttl_hours)
        return datetime.now() > expiry_time
    
    def to_dict(self) -> dict:
        """Serialize cache entry."""
        return {
            "value": self.value,
            "created_at": self.created_at.isoformat(),
            "ttl_hours": self.ttl_hours,
        }


class ProfileCache:
    """Cache for data profile analysis results."""
    
    @staticmethod
    def compute_profile_hash(file_paths: list[str]) -> str:
        """Compute stable hash of file paths for cache key."""
        file_str = "|".join(sorted(file_paths))
        return hashlib.md5(file_str.encode()).hexdigest()[:16]
    
    @staticmethod
    def get(
        file_paths: list[str],
        run_id: str = "default",
    ) -> Optional[dict]:
        """Retrieve cached profile if valid.
        
        Args:
            file_paths: List of data files profiled
            run_id: Run ID for namespace
        
        Returns:
            Cached profile dict or None if not found/expired
        """
        cache_key = ProfileCache.compute_profile_hash(file_paths)
        cache_file = PROFILE_CACHE_DIR / f"{run_id}_{cache_key}.json"
        
        if not cache_file.exists():
            return None
        
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                cached = json.load(f)
            
            entry = CacheEntry(cached.get("value"), cached.get("ttl_hours", DEFAULT_TTL_HOURS))
            if not entry.is_expired():
                return cached.get("value")
            
            # Expired, remove it
            cache_file.unlink()
            return None
        
        except Exception:
            return None
    
    @staticmethod
    def set(
        file_paths: list[str],
        profile_data: dict,
        run_id: str = "default",
        ttl_hours: int = DEFAULT_TTL_HOURS,
    ) -> bool:
        """Cache profile analysis results.
        
        Args:
            file_paths: List of data files profiled
            profile_data: Profile analysis result
            run_id: Run ID for namespace
            ttl_hours: Time-to-live in hours
        
        Returns:
            True if cached successfully
        """
        cache_key = ProfileCache.compute_profile_hash(file_paths)
        cache_file = PROFILE_CACHE_DIR / f"{run_id}_{cache_key}.json"
        
        try:
            entry = CacheEntry(profile_data, ttl_hours)
            with open(cache_file, "w", encoding="utf-8") as f:
                json.dump(entry.to_dict(), f, default=str)
            return True
        except Exception:
            return False


class STTMCache:
    """Cache for STTM generation results."""
    
    @staticmethod
    def compute_sttm_hash(profile_path: str, layer: str, business_intent: str) -> str:
        """Compute cache key from profile + layer + intent."""
        key_str = f"{profile_path}|{layer}|{business_intent}"
        return hashlib.md5(key_str.encode()).hexdigest()[:16]
    
    @staticmethod
    def get(
        profile_path: str,
        layer: str,  # "bronze", "silver", "gold"
        business_intent: str,
        run_id: str = "default",
    ) -> Optional[str]:
        """Retrieve cached STTM CSV path if valid.
        
        Args:
            profile_path: Path to profile JSON
            layer: Medallion layer name
            business_intent: Business question/intent
            run_id: Run ID for namespace
        
        Returns:
            Path to cached STTM CSV or None
        """
        cache_key = STTMCache.compute_sttm_hash(profile_path, layer, business_intent)
        cache_file = RESULT_CACHE_DIR / f"{run_id}_{layer}_{cache_key}.csv"
        
        if cache_file.exists():
            return str(cache_file)
        
        return None
    
    @staticmethod
    def set(
        profile_path: str,
        layer: str,
        business_intent: str,
        sttm_csv_path: str,
        run_id: str = "default",
    ) -> bool:
        """Cache STTM generation result.
        
        Args:
            profile_path: Path to profile JSON
            layer: Medallion layer name
            business_intent: Business question/intent
            sttm_csv_path: Path to generated STTM CSV
            run_id: Run ID for namespace
        
        Returns:
            True if cached successfully
        """
        cache_key = STTMCache.compute_sttm_hash(profile_path, layer, business_intent)
        cache_file = RESULT_CACHE_DIR / f"{run_id}_{layer}_{cache_key}.csv"
        
        try:
            # Copy STTM to cache
            import shutil
            shutil.copy(sttm_csv_path, cache_file)
            return True
        except Exception:
            return False


class ResultCache:
    """General-purpose result caching with TTL."""
    
    @staticmethod
    def compute_cache_key(operation: str, *args, **kwargs) -> str:
        """Compute cache key from operation and arguments."""
        key_parts = [operation]
        key_parts.extend(str(arg) for arg in args)
        key_parts.extend(f"{k}={v}" for k, v in sorted(kwargs.items()))
        
        key_str = "|".join(key_parts)
        return hashlib.md5(key_str.encode()).hexdigest()[:16]
    
    @staticmethod
    def get(
        operation: str,
        *args,
        run_id: str = "default",
        **kwargs,
    ) -> Optional[Any]:
        """Retrieve cached result if valid."""
        cache_key = ResultCache.compute_cache_key(operation, *args, **kwargs)
        cache_file = RESULT_CACHE_DIR / f"{run_id}_{operation}_{cache_key}.pkl"
        
        if not cache_file.exists():
            return None
        
        try:
            with open(cache_file, "rb") as f:
                cached_data = pickle.load(f)
            
            entry = CacheEntry(
                cached_data.get("value"),
                cached_data.get("ttl_hours", DEFAULT_TTL_HOURS),
            )
            if not entry.is_expired():
                return cached_data.get("value")
            
            cache_file.unlink()
            return None
        except Exception:
            return None
    
    @staticmethod
    def set(
        operation: str,
        value: Any,
        *args,
        run_id: str = "default",
        ttl_hours: int = DEFAULT_TTL_HOURS,
        **kwargs,
    ) -> bool:
        """Cache a result."""
        cache_key = ResultCache.compute_cache_key(operation, *args, **kwargs)
        cache_file = RESULT_CACHE_DIR / f"{run_id}_{operation}_{cache_key}.pkl"
        
        try:
            entry = CacheEntry(value, ttl_hours)
            with open(cache_file, "wb") as f:
                pickle.dump(entry.to_dict(), f)
            return True
        except Exception:
            return False


def cached(ttl_hours: int = DEFAULT_TTL_HOURS) -> Callable:
    """Decorator for caching function results.
    
    ENHANCEMENT: Transparently cache expensive computations.
    
    Example:
        @cached(ttl_hours=12)
        def expensive_analysis(data_path: str) -> dict:
            return analyze(data_path)
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        def wrapper(*args, run_id: str = "default", **kwargs) -> T:
            cache_key = ResultCache.compute_cache_key(func.__name__, *args, **kwargs)
            
            # Try to get from cache
            cached_value = ResultCache.get(
                func.__name__,
                *args,
                run_id=run_id,
                **kwargs,
            )
            if cached_value is not None:
                return cached_value
            
            # Compute and cache
            result = func(*args, **kwargs)
            ResultCache.set(
                func.__name__,
                result,
                *args,
                run_id=run_id,
                ttl_hours=ttl_hours,
                **kwargs,
            )
            return result
        
        return wrapper
    
    return decorator
