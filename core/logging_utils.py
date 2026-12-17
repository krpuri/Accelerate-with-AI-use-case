"""Structured logging utilities with run_id correlation and level-based filtering.

Replaces bare print() calls across agents with structured JSON logging
that integrates with audit trail for full observability.
"""

import json
import logging
import sys
from pathlib import Path
from datetime import datetime, timezone
from typing import Any

from core.config import AUDIT_DIR


class StructuredLogger:
    """JSON-structured logger with run_id correlation and audit integration."""

    def __init__(self, agent_name: str, run_id: str):
        self.agent_name = agent_name
        self.run_id = run_id
        self.log_file = AUDIT_DIR / f"{run_id}.jsonl"

    def log(
        self,
        level: str,
        action: str,
        message: str = "",
        **kwargs,
    ) -> None:
        """Log a structured event with level, action, and metadata.

        Args:
            level: "debug", "info", "warn", "error"
            action: High-level operation (e.g., "file_ingestion_started")
            message: Human-readable message
            **kwargs: Additional structured fields
        """
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "run_id": self.run_id,
            "agent": self.agent_name,
            "level": level.upper(),
            "action": action,
            "message": message,
            **kwargs,
        }

        # Write to JSONL audit trail
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

        # Also print for immediate visibility (with level indication)
        level_indicator = {
            "debug": "[DBG]",
            "info": "[INF]",
            "warn": "[WRN]",
            "error": "[ERR]",
            "critical": "[CRIT]",
        }.get(level, "[LOG]")

        try:
            print(f"{level_indicator} [{self.agent_name}] {message}")
        except (UnicodeEncodeError, OSError):
            # Fallback to ASCII if Unicode fails
            print(f"[{self.agent_name}] {message}".encode("ascii", errors="replace").decode("ascii"))

    def debug(self, action: str, message: str = "", **kwargs) -> None:
        """Log debug-level message."""
        self.log("debug", action, message, **kwargs)

    def info(self, action: str, message: str = "", **kwargs) -> None:
        """Log info-level message."""
        self.log("info", action, message, **kwargs)

    def warn(self, action: str, message: str = "", **kwargs) -> None:
        """Log warning-level message."""
        self.log("warn", action, message, **kwargs)

    def error(self, action: str, message: str = "", **kwargs) -> None:
        """Log error-level message."""
        self.log("error", action, message, **kwargs)

    def critical(self, action: str, message: str = "", **kwargs) -> None:
        """Log a critical-level message (new: for failures that abort a run)."""
        self.log("critical", action, message, **kwargs)

    def get_logs(self) -> list[dict]:
        """Retrieve all logs for this run."""
        if not self.log_file.exists():
            return []
        with open(self.log_file, "r", encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]


def get_logger(agent_name: str, run_id: str) -> StructuredLogger:
    """Factory function for creating loggers."""
    return StructuredLogger(agent_name, run_id)
