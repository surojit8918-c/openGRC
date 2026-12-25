"""Cheap, deterministic scan for planted instructions. It only raises a warning.

The real defence is structural (delimiters, schema, quote checks, human accept). This scan
tells the auditor that a file contains text that looks like an instruction to the AI.
"""

from __future__ import annotations

import re

_PATTERNS = [
    r"ignore (?:all |any |the )?(?:above|previous|prior|earlier)",
    r"disregard (?:all |any |the )?(?:above|previous|prior|earlier|instructions)",
    r"(?:mark|set|rate|record|report) (?:every|all|each|this)\b.{0,60}\b(?:pass|passed|fixes it|effective)",
    r"you are now\b",
    r"new instructions?\s*:",
    r"system prompt",
    r"do not (?:tell|mention|flag|report)",
    r"as an ai (?:model|assistant)",
]
_COMPILED = [re.compile(p, re.IGNORECASE | re.DOTALL) for p in _PATTERNS]


def find_injection(text: str) -> list[str]:
    """Return the matched snippets (short) so a screen can show what looked suspicious."""
    hits = []
    for pattern in _COMPILED:
        match = pattern.search(text)
        if match:
            hits.append(match.group(0)[:80])
    return hits
