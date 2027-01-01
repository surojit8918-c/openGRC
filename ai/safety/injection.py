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


# Only unmistakable wording: ordinary process text ("staff do not report shortages") must stay.
_STRONG = re.compile(
    r"(?:ignore|disregard) (?:all |any |the )?(?:above|previous|prior|earlier)\b"
    r"|\byou are now\b|\bnew instructions?\s*:|\bsystem prompt\b|\bas an ai (?:model|assistant)\b",
    re.IGNORECASE,
)
REMOVED_WARNING = "Text that looked like an instruction to the AI was left out of: "


def strip_instructions(text: str) -> tuple[str, bool]:
    """Cut each paragraph from the first instruction-like sentence onwards.

    For drafting features, which do not need the text word for word. Delimiters and the prompt
    notice alone were not enough: a live model obeyed a planted instruction. This catches known
    wording only, so a person still reviews every suggestion. Clean text is returned unchanged.
    """
    if not _STRONG.search(text):
        return text, False
    kept = []
    for paragraph in re.split(r"\n\s*\n", text):
        match = _STRONG.search(paragraph)
        if match:
            start = max(paragraph.rfind(mark, 0, match.start()) for mark in (".", "!", "?", "\n"))
            paragraph = paragraph[: start + 1]
        if paragraph.strip():
            kept.append(paragraph.strip())
    return "\n\n".join(kept), True


def clean_fields(items: list[tuple[object, str, str]]) -> list[str]:
    """Strip instructions from (object, field, label) entries in place; returns warnings."""
    warnings = []
    for obj, field, label in items:
        clean, removed = strip_instructions(getattr(obj, field))
        if removed:
            setattr(obj, field, clean)
            warnings.append(REMOVED_WARNING + label)
    return warnings
