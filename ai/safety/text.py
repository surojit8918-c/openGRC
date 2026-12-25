"""AI output is always shown as plain text, never as HTML.

The templates must render it with Django's default escaping (never `|safe`). This helper adds
a second layer: it removes control characters and a short list of dangerous HTML tags. It does
not strip angle brackets in general, so email addresses like <a@b.com> survive.
"""

from __future__ import annotations

import re
from typing import Any

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_TAGS = re.compile(
    r"</?\s*(?:script|style|iframe|object|embed|img|svg|a|form|input|button|link|meta|base)(?=[\s/>])[^>]*>",
    re.IGNORECASE,
)
_BLANKS = re.compile(r"\n{3,}")


def to_plain_text(value: str) -> str:
    value = _CONTROL.sub("", value)
    value = _TAGS.sub("", value)
    return _BLANKS.sub("\n\n", value).strip()


def plain(obj: Any) -> Any:
    """Apply to_plain_text to every string inside a dict/list/str (use on model_dump())."""
    if isinstance(obj, str):
        return to_plain_text(obj)
    if isinstance(obj, list):
        return [plain(x) for x in obj]
    if isinstance(obj, dict):
        return {k: plain(v) for k, v in obj.items()}
    return obj
