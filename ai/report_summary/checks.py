"""Checks beyond "is this number somewhere in the data": is it the RIGHT number?"""

from __future__ import annotations

import re

from ai.safety.numbers import canon, numbers_in, words_to_digits

_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
          "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}  # fmt: skip
_N = r"(?<![\w.-])(\d+|" + "|".join(_WORDS) + r")"
_SEV = r"(critical|high|medium|low)"
_PATTERNS = [
    (rf"{_N}\s+{_SEV}(?:[- ](?:severity|rated))?\s+issues?\b", None),
    (rf"{_N}\s+(open|closed|draft)\s+issues?\b", None),
    (rf"{_N}\s+issues?\s+(?:was|were)\s+(?:raised|identified|found)", "issues raised"),
    (rf"{_N}\s+controls?\s+(?:was|were)\s+(?:found\s+to\s+be\s+)?effective", "controls effective"),
    (
        rf"{_N}\s+(?:controls?\s+)?(?:was|were)\s+(?:found\s+to\s+be\s+)?ineffective",
        "controls ineffective",
    ),
    (rf"tested\s+{_N}\s+controls?\b", "controls tested"),
    (rf"{_N}\s+controls?\s+(?:was|were)\s+tested", "controls tested"),
    (rf"(?:using|across)\s+{_N}\s+samples\b", "samples tested"),
    (rf"{_N}\s+overdue\s+actions?\b", "overdue actions"),
]


def wrong_counts(text: str, facts: dict[str, int]) -> list[str]:
    lookup = {k.lower(): v for k, v in facts.items()}
    wrong = []
    text = words_to_digits(text)
    for pattern, key in _PATTERNS:
        for m in re.finditer(pattern, text, re.IGNORECASE):
            raw = m.group(1).lower()
            value = _WORDS[raw] if raw in _WORDS else int(canon(raw))
            name = key or f"{m.group(2).lower()} issues"
            if name in lookup and value != lookup[name]:
                wrong.append(f"'{m.group(0)}' (the data says {lookup[name]} {name})")
    return wrong


def uncited_numbers(
    text: str, cited: set[str], issue_numbers: dict[str, set[str]], general: set[str]
):
    """Numbers that only an issue's text contains, used without citing that issue."""
    only_in_issues = set().union(*issue_numbers.values(), set()) - general
    from_cited = set().union(*[issue_numbers.get(r, set()) for r in cited], set())
    return sorted((set(numbers_in(text)) & only_in_issues) - from_cited)
