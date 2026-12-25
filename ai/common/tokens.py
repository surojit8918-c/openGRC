"""Token estimate from the requirements: characters / 4, plus a 20% margin."""

from __future__ import annotations

import math

CHARS_PER_TOKEN = 4
MARGIN = 1.2


def estimate_tokens(text: str) -> int:
    return math.ceil(len(text) / CHARS_PER_TOKEN * MARGIN)


def truncate_to_tokens(text: str, max_tokens: int) -> tuple[str, bool]:
    """Cut text so that estimate_tokens(result) <= max_tokens. Returns (text, was_cut)."""
    if estimate_tokens(text) <= max_tokens:
        return text, False
    max_chars = int(max_tokens * CHARS_PER_TOKEN / MARGIN)
    return text[:max_chars], True
