"""Agent observability logger.

Captures plan, reasoning, tool calls, inputs, outputs, timing, and metrics for every
agent invocation. Writes a structured JSON trace to data/traces/ alongside
existing audit logs. Zero changes to any agent's input/output contract.

ENHANCEMENTS:
- Metrics collection: tokens_used, join_cardinality, cache_hits, memory_peak
- Smarter text truncation: capture key content (first + last) instead of middle
- Correlation IDs for tracking transformations across phases

Usage in any agent::

    trace = AgentTrace("bronze_agent", run_id)
    trace.set_input(input_files=input_files, sttm_path=sttm_path)
    result = agent.invoke(...)
    trace.extract_from_messages(result.get("messages", []))
    trace.record_metric("join_cardinality", 1000000)
    trace.set_output(output_paths=output_paths).complete()
"""

import json
import time
from pathlib import Path
from datetime import datetime, timezone
from typing import Any

TRACES_DIR = Path("data/traces")
TRACES_DIR.mkdir(parents=True, exist_ok=True)


def _smart_truncate(text: str, max_len: int = 600) -> str:
    """Smart truncation: keep first + last parts, discard middle.
    
    Better than simple [:600] for preserving context in reasoning steps.
    """
    if len(text) <= max_len:
        return text
    
    # Split into first 40% and last 40% of target length
    first_len = max_len // 2 - 20  # Leave room for "..."
    last_len = max_len // 2 - 20
    
    return text[:first_len] + f" …[{len(text) - first_len - last_len} chars trimmed]… " + text[-last_len:]


def _extract_token_usage(msg) -> dict:
    """Best-effort extraction of token usage from a LangChain AIMessage.

    Different LangChain/provider integrations expose usage differently —
    this checks the two common shapes (`usage_metadata`, and the older
    `response_metadata["token_usage"]`) and returns {} if neither is present
    or parseable. Never raises: a missing/malformed usage field just means
    no metric gets recorded for that message, nothing else is affected.
    """
    try:
        usage = getattr(msg, "usage_metadata", None)
        if isinstance(usage, dict) and usage:
            return {
                "input_tokens": usage.get("input_tokens", 0) or 0,
                "output_tokens": usage.get("output_tokens", 0) or 0,
                "total_tokens": usage.get("total_tokens", 0) or 0,
            }
        meta = getattr(msg, "response_metadata", None)
        if isinstance(meta, dict):
            token_usage = meta.get("token_usage")
            if isinstance(token_usage, dict) and token_usage:
                return {
                    "input_tokens": token_usage.get("prompt_tokens", 0) or 0,
                    "output_tokens": token_usage.get("completion_tokens", 0) or 0,
                    "total_tokens": token_usage.get("total_tokens", 0) or 0,
                }
    except Exception:
        pass
    return {}


class AgentTrace:
    """Collects full observability data for a single agent invocation.

    Captures:
    - agent name, run_id, start timestamp
    - inputs passed to the agent
    - plan extracted from the agent's first substantive reasoning message
    - every tool call made (tool name + args)
    - step-by-step reasoning (task input → ai reasoning → tool results)
    - final outputs produced
    - wall-clock duration and terminal status (success / failed)
    - metrics: tokens used, join cardinality, cache hits, etc.
    """

    def __init__(self, agent_name: str, run_id: str):
        self.agent_name = agent_name
        self.run_id = run_id
        self.start_time = time.time()
        self.trace: dict[str, Any] = {
            "agent": agent_name,
            "run_id": run_id,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "input": {},
            "plan": "",
            "tool_calls": [],
            "reasoning_steps": [],
            "output": {},
            "metrics": {},  # NEW: Token usage, cardinality, cache hits, memory
            "correlation_ids": {},  # NEW: Track transformations across phases
            "duration_seconds": 0.0,
            "status": "started",
        }

    def set_input(self, **kwargs) -> "AgentTrace":
        """Record the inputs this agent received from its caller."""
        self.trace["input"] = {k: v for k, v in kwargs.items()}
        return self

    def set_plan(self, plan: str) -> "AgentTrace":
        """Manually set the agent's stated plan (overrides auto-extraction)."""
        self.trace["plan"] = plan
        return self

    def set_output(self, **kwargs) -> "AgentTrace":
        """Record the final outputs this agent produced."""
        self.trace["output"] = {k: v for k, v in kwargs.items()}
        return self

    def record_metric(self, metric_name: str, value: float | int) -> "AgentTrace":
        """Record a numeric metric (tokens used, cardinality, cache hits, etc.).
        
        ENHANCEMENT: Track operational metrics for performance and cost analysis.
        
        Examples:
            trace.record_metric("tokens_used", response.usage.total_tokens)
            trace.record_metric("join_cardinality", 1000000)
            trace.record_metric("cache_hit_rate", 0.85)
            trace.record_metric("memory_peak_mb", 4096)
        """
        self.trace["metrics"][metric_name] = value
        return self

    def set_correlation_id(self, context: str, correlation_id: str) -> "AgentTrace":
        """Set a correlation ID for tracking transformations across phases.
        
        ENHANCEMENT: Link audit entries and state across phase transitions.
        
        Args:
            context: E.g., "sttm_rule_id", "file_ingestion_id", "join_operation_id"
            correlation_id: ID to track transformations
            
        Example:
            trace.set_correlation_id("sttm_bronze_rule_001", rule_id)
        """
        self.trace["correlation_ids"][context] = correlation_id
        return self

    def extract_from_messages(self, messages: list) -> "AgentTrace":
        """Parse LangGraph message history to extract plan, tool calls, and reasoning.

        Handles HumanMessage, AIMessage (with optional tool_calls list), and
        ToolMessage. Unknown message types are silently skipped — safe to call
        with any message list including empty ones.
        
        ENHANCEMENT: Uses smart_truncate() to preserve first + last context instead
        of discarding middle reasoning steps.
        """
        tool_calls: list[dict] = []
        reasoning_steps: list[dict] = []
        plan_text: str = ""
        input_tokens_total = 0
        output_tokens_total = 0
        total_tokens_total = 0
        tokens_found = False

        for msg in messages:
            msg_type = type(msg).__name__
            content = getattr(msg, "content", "")

            if msg_type == "HumanMessage":
                if isinstance(content, str) and content.strip():
                    reasoning_steps.append({
                        "role": "task_input",
                        "content": _smart_truncate(content.strip(), 400),
                    })

            elif msg_type == "AIMessage":
                # Capture every tool call the agent decided to make
                raw_tool_calls = getattr(msg, "tool_calls", []) or []
                for tc in raw_tool_calls:
                    tool_calls.append({
                        "tool": (
                            tc.get("name", "unknown")
                            if isinstance(tc, dict)
                            else getattr(tc, "name", "unknown")
                        ),
                        "args": (
                            tc.get("args", {})
                            if isinstance(tc, dict)
                            else getattr(tc, "args", {})
                        ),
                    })
                if isinstance(content, str) and content.strip():
                    reasoning_steps.append({
                        "role": "ai_reasoning",
                        "content": _smart_truncate(content.strip(), 600),  # Uses smart truncate
                    })
                    # First substantive AI message is treated as the plan
                    if not plan_text and len(content.strip()) > 20:
                        plan_text = _smart_truncate(content.strip(), 600)

                # NEW: accumulate token usage if the LLM response reported it.
                # Silently skipped for mocked/test messages (see _extract_token_usage).
                usage = _extract_token_usage(msg)
                if usage:
                    tokens_found = True
                    input_tokens_total += usage.get("input_tokens", 0)
                    output_tokens_total += usage.get("output_tokens", 0)
                    total_tokens_total += usage.get("total_tokens", 0)

            elif msg_type == "ToolMessage":
                tool_name = getattr(msg, "name", "unknown_tool")
                raw = content if isinstance(content, str) else str(content)
                reasoning_steps.append({
                    "role": "tool_result",
                    "tool": tool_name,
                    "content": _smart_truncate(raw, 400),
                })

        self.trace["tool_calls"] = tool_calls
        self.trace["reasoning_steps"] = reasoning_steps
        if plan_text and not self.trace["plan"]:
            self.trace["plan"] = plan_text

        if tokens_found:
            self.record_metric("input_tokens", input_tokens_total)
            self.record_metric("output_tokens", output_tokens_total)
            self.record_metric("total_tokens", total_tokens_total or (input_tokens_total + output_tokens_total))

        return self

    def complete(self, status: str = "success") -> dict:
        """Finalise the trace, append to disk, print a one-line summary."""
        self.trace["duration_seconds"] = round(time.time() - self.start_time, 3)
        self.trace["status"] = status
        self._save()
        self._print_summary()
        return self.trace

    def fail(self, error: str) -> dict:
        """Record failure reason, finalise, and save."""
        self.trace["error"] = error
        return self.complete(status="failed")

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _save(self):
        """Append this trace as a JSON entry to per-agent trace file for this run."""
        path = TRACES_DIR / f"trace_{self.agent_name}_{self.run_id[:8]}.json"
        existing: list = []
        if path.exists():
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                existing = data if isinstance(data, list) else [data]
            except Exception:
                existing = []
        existing.append(self.trace)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(existing, f, indent=2, default=str)

    def _print_summary(self):
        d = self.trace["duration_seconds"]
        tools_called = [t["tool"] for t in self.trace["tool_calls"]]
        steps = len(self.trace["reasoning_steps"])
        
        # ENHANCEMENT: Include metrics in summary output
        metrics_str = ""
        if self.trace["metrics"]:
            metrics_items = [f"{k}={v}" for k, v in self.trace["metrics"].items()]
            metrics_str = f" metrics=[{', '.join(metrics_items)}]"
        
        print(
            f"[TRACE][{self.agent_name}] status={self.trace['status']} "
            f"duration={d}s tools_called={tools_called} reasoning_steps={steps}{metrics_str}"
        )
        if self.trace.get("plan"):
            print(f"[TRACE][{self.agent_name}] plan_preview={self.trace['plan'][:150]}")
