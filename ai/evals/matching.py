"""Forgiving phrase matching for answer keys.

A key phrase such as "without approval" should match "paid without manager approval" and
"unauthorised" should match "unauthorized" or "unauthorization". Matching is per item (one
drafted risk at a time) and ignores spelling variants (-ise/-ize), word endings and word order.
Anything this still misses is handed to the judge, which reads meaning.
"""

from __future__ import annotations

import re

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
    "with",
    "as",
}


def _spelling(text: str) -> str:
    text = text.casefold()
    text = re.sub(r"isation", "ization", text)
    text = re.sub(r"is(ed|es|ing|e)\b", r"iz\1", text)
    return text


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", _spelling(text))


def _stem(word: str) -> str:
    if len(word) >= 6:
        return word[:5]
    if len(word) == 5:
        return word[:4]
    return word


def phrase_matches(phrase: str, text: str) -> bool:
    """True if every content word of `phrase` appears (by stem) somewhere in `text`."""
    words = [w for w in tokens(phrase) if w not in _STOP]
    haystack = tokens(text)
    if len(words) == 2 and any(t.startswith("".join(words)) for t in haystack):
        return True  # "call back" written as "callback"
    return bool(words) and all(any(t.startswith(_stem(w)) for t in haystack) for w in words)


def any_phrase_matches(phrases: list[str], text: str) -> bool:
    return any(phrase_matches(p, text) for p in phrases)
