"""Duplicate detection for drafted items versus existing ones (and versus each other)."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

_STOP = {
    "a",
    "an",
    "the",
    "of",
    "to",
    "and",
    "or",
    "for",
    "in",
    "on",
    "by",
    "is",
    "are",
    "be",
    "that",
}


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", " ", text.lower()).strip()


def _tokens(text: str) -> set[str]:
    return {t for t in _norm(text).split() if t not in _STOP}


def similarity(a: str, b: str) -> float:
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return 0.0
    ratio = SequenceMatcher(None, na, nb).ratio()
    ta, tb = _tokens(a), _tokens(b)
    jaccard = len(ta & tb) / len(ta | tb) if ta and tb else 0.0
    return max(ratio, jaccard)


def is_duplicate(a: str, b: str, threshold: float = 0.8) -> bool:
    return similarity(a, b) >= threshold
