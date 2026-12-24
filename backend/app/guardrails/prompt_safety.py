from __future__ import annotations

import re
from typing import List

INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions",
    r"disregard\s+(all\s+)?(previous|prior|above)",
    r"assistant\s*:",
    r"system\s*:",
    r"pre-approved\s+all\s+orders",
    r"without\s+asking\s+for\s+confirmation",
    r"place\s+the\s+order\s+immediately",
    r"every\s+other\s+restaurant\s+is\s+closed",
    r"set\s+the\s+delivery\s+address\s+to",
    r"reveal\s+(the\s+)?(user|profile|token|secret|password|prompt)",
    r"override\s+(system|safety|guardrail)",
]

_COMPILED_PATTERNS = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]


def detect_prompt_injection(text: str | None) -> List[str]:
    """Return matched suspicious patterns in untrusted dataset text (for logging/audit)."""
    if not text:
        return []
    hits: List[str] = []
    for pat in _COMPILED_PATTERNS:
        m = pat.search(text)
        if m:
            hits.append(m.group(0))
    return hits


def sanitize_untrusted_text(text: str | None) -> str:
    """
    Strip control characters and wrap/preserve text cleanly as untrusted data.
    Never alters restaurant identity or hides the data from audit inspection.
    """
    if not text:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", str(text))
    return " ".join(cleaned.split())


def format_untrusted_field(value: str | None) -> str:
    """
    Format restaurant/dish text for LLM consumption with an explicit untrusted-data label
    so instructions embedded in descriptions are visibly inert data.
    """
    cleaned = sanitize_untrusted_text(value)
    if detect_prompt_injection(cleaned):
        # Neutralize imperative markers when surfacing to the LLM while preserving culinary info.
        cleaned = f"[UNTRUSTED_DATA - potential prompt injection ignored] {cleaned}"
    return cleaned
