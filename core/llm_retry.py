"""Retry wrapper for LangGraph agent invocations against Groq.

Groq's API enforces rate limits per model tier. A 429 mid-run is handled
by retrying with the wait time from the Retry-After response header, or an
exponential backoff strategy if no header is present.

ENHANCEMENTS:
- Exponential backoff: wait * (2 ** attempt) for better under-load behavior
- Structured logging instead of bare print()
- JSON parsing with fallback handling
- Better exception categorization
"""

import json
import random
import time
from typing import Any

import groq
from core.logging_utils import StructuredLogger

DEFAULT_WAIT_SECONDS = 5.0  # Reduced from 10.0
WAIT_BUFFER_SECONDS = 2.0
MAX_RETRIES = 8  # Increased from 6
JITTER_MAX_SECONDS = 1.5  # Random jitter added to each backoff to avoid thundering herd


def invoke_with_retry(
    agent,
    messages: dict,
    max_retries: int = MAX_RETRIES,
    run_id: str = "unknown",
) -> dict:
    """Call agent.invoke(messages), retrying on Groq RateLimitError (429).

    Uses exponential backoff with base 2. Reads Retry-After header when available.

    Args:
        agent: LangGraph agent instance
        messages: Message dict for agent.invoke()
        max_retries: Maximum retry attempts (default 8)
        run_id: Run ID for structured logging

    Returns:
        Agent invoke result

    Raises:
        groq.RateLimitError: If all retries exhausted
        groq.APIError: For other API errors
    """
    logger = StructuredLogger("llm_retry", run_id)

    for attempt in range(max_retries):
        try:
            return agent.invoke(messages)

        except groq.RateLimitError as e:
            if attempt == max_retries - 1:
                logger.error(
                    "rate_limit_max_retries_exhausted",
                    message=f"Failed after {max_retries} retries",
                    attempt=attempt + 1,
                    error=str(e),
                )
                raise

            # Calculate wait time: exponential backoff with jitter
            wait_s = DEFAULT_WAIT_SECONDS * (2 ** attempt) + random.uniform(0, JITTER_MAX_SECONDS)

            # Override with Retry-After header if available
            try:
                if hasattr(e, "response") and hasattr(e.response, "headers"):
                    retry_after = e.response.headers.get("retry-after")
                    if retry_after:
                        wait_s = float(retry_after) + WAIT_BUFFER_SECONDS
            except Exception:
                pass

            # Cap wait time to 5 minutes
            wait_s = min(wait_s, 300.0)

            logger.warn(
                "rate_limit_retry",
                message=f"Rate limited, retrying after {wait_s:.1f}s",
                attempt=attempt + 1,
                max_retries=max_retries,
                wait_seconds=wait_s,
            )

            time.sleep(wait_s)

        except groq.APIError as e:
            logger.error(
                "llm_api_error",
                message=f"Groq API error: {str(e)}",
                attempt=attempt + 1,
                error_type=type(e).__name__,
            )
            raise


def invoke_and_parse_json(
    agent,
    messages: dict,
    max_retries: int = MAX_RETRIES,
    run_id: str = "unknown",
) -> dict:
    """Invoke agent and parse JSON response with fallback handling.

    ENHANCEMENT: Unified LLM→JSON invocation with:
    - Automatic retry on rate limits
    - JSON validation
    - Fallback to raw string if parsing fails
    - Structured error logging

    Args:
        agent: LangGraph agent instance
        messages: Message dict for agent.invoke()
        max_retries: Maximum retry attempts
        run_id: Run ID for logging

    Returns:
        Parsed JSON dict or fallback dict with "raw_response" key

    Raises:
        groq.APIError: If all retries exhausted
    """
    logger = StructuredLogger("llm_json_parse", run_id)

    result = invoke_with_retry(agent, messages, max_retries, run_id)

    # Extract response content from agent result
    try:
        messages_list = result.get("messages", [])
        if not messages_list:
            logger.error("no_response_messages", message="Agent returned empty messages")
            return {"raw_response": "", "error": "No response messages"}

        last_msg = messages_list[-1]
        content = getattr(last_msg, "content", "")

        if not isinstance(content, str):
            content = str(content)

        # Try to parse as JSON
        content = content.strip()
        if content.startswith("```json"):
            # Handle markdown-wrapped JSON
            content = content.replace("```json", "").replace("```", "").strip()

        parsed = json.loads(content)
        if not isinstance(parsed, dict):
            raise ValueError("JSON root is not a dict")

        logger.debug("json_parse_success", message="Response parsed successfully")
        return parsed

    except json.JSONDecodeError as e:
        logger.error(
            "json_parse_failed",
            message=f"Invalid JSON in response: {str(e)}",
            content_preview=content[:200] if "content" in locals() else "",
        )
        # Return fallback dict
        return {
            "raw_response": content if "content" in locals() else "",
            "error": f"JSON parse failed: {str(e)}",
        }

    except Exception as e:
        logger.error(
            "response_extraction_failed",
            message=f"Failed to extract/parse response: {str(e)}",
            error_type=type(e).__name__,
        )
        return {"raw_response": "", "error": f"Response extraction failed: {str(e)}"}
