"""Shared response-parsing helpers for STTM generation.

The original module repeated the same "strip markdown fences, find the
outermost [ ... ], json.loads it" logic in four separate places (the Bronze,
Silver, and Gold tool functions, plus the direct Gold LLM call). This module
consolidates that into one function so there's a single place to fix if the
LLM's output format ever needs different handling.
"""

import json


def extract_json_array(raw: str) -> list:
    """Strip optional markdown code fences and parse the first JSON array in `raw`.

    Returns an empty list if no valid JSON array is found — callers already
    treat an empty result as "the LLM didn't return usable rows", so this
    keeps that behavior without raising.
    """
    text = raw
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0]
    elif "```" in text:
        text = text.split("```")[1].split("```")[0]
    text = text.strip()

    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1:
        return []

    try:
        parsed = json.loads(text[start:end + 1])
    except (json.JSONDecodeError, ValueError):
        return []

    return parsed if isinstance(parsed, list) else []


def extract_sttm_rows_from_messages(messages: list) -> list[dict]:
    """Scan agent message history (reverse order) for a JSON array of STTM rows.

    Returns the first non-empty array found, scanning from the most recent
    message backwards (the final answer is usually the last message).
    """
    for msg in reversed(messages):
        content = getattr(msg, "content", "")
        if not isinstance(content, str):
            continue
        rows = extract_json_array(content)
        if rows:
            return rows
    return []
