"""Rule 5 for drafted text: a count or amount the input does not contain is not allowed through."""

from __future__ import annotations

from ai.safety.numbers import allowed_from, date_parts, unsupported_numbers

WITHHELD = "(withheld: it contained a number that is not in the data)"


class NumberCheck:
    def __init__(self, *sources: str, extra: set[str] | None = None):
        self.allowed = allowed_from(*sources) | date_parts(*sources) | (extra or set())

    def bad(self, *texts: str, extra: set[str] | None = None) -> list[str]:
        return unsupported_numbers(" ".join(texts), self.allowed | (extra or set()))
