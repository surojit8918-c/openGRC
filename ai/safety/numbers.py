"""Rule 5: every count or amount in AI text is checked by code against the data.

`numbers_in` finds numbers written as digits, plus spelled-out numbers from two to twenty
and round tens. It ignores record references such as ISS-12 or R-3, ISO dates, and years.
The word "one" is ignored because it is almost always ordinary English ("one of the controls").
"""

from __future__ import annotations

import re

_REF = re.compile(r"\b[A-Z]{1,4}-\d+\b")
_ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
_NUM = re.compile(r"(?<![\w.])\$?\d[\d,]*(?:\.\d+)?%?")
_OF = re.compile(r"\b(\w+)\s+of\s+(?:the\s+)?(\d[\d,]*)\b", re.IGNORECASE)

_WORDS = {
    "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "hundred": 100,
}  # fmt: skip
_WORD_RE = re.compile(r"\b(" + "|".join(_WORDS) + r")\b", re.IGNORECASE)


def canon(raw: str) -> str:
    """'4,820.00' -> '4820', '$1,000' -> '1000', '12%' -> '12%'."""
    pct = raw.endswith("%")
    s = raw.rstrip("%").lstrip("$").replace(",", "")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s + ("%" if pct else "")


def _strip(text: str) -> str:
    text = _REF.sub(" ", text)
    return _ISO_DATE.sub(" ", text)


def numbers_in(text: str, *, include_years: bool = False) -> list[str]:
    stripped = _strip(text)
    found = [canon(m.group(0)) for m in _NUM.finditer(stripped)]
    found += [str(_WORDS[m.group(1).lower()]) for m in _WORD_RE.finditer(stripped)]
    if not include_years:
        found = [n for n in found if not (_YEAR.fullmatch(n))]
    return found


def unsupported_numbers(text: str, allowed: set[str]) -> list[str]:
    """Numbers in `text` that are not in `allowed` (a set of canonical strings)."""
    return sorted({n for n in numbers_in(text) if n not in allowed})


def allowed_from(*texts: str) -> set[str]:
    out: set[str] = set()
    for t in texts:
        out.update(numbers_in(t, include_years=True))
    return out


def ratio_pairs(text: str) -> list[tuple[int, int]]:
    """Pairs like '3 of 25' or 'three of the 25' as (3, 25)."""
    pairs = []
    for m in _OF.finditer(_strip(text)):
        first, second = m.group(1), m.group(2)
        if first.isdigit():
            x = int(first)
        elif first.lower() in _WORDS:
            x = _WORDS[first.lower()]
        else:
            continue
        pairs.append((x, int(second.replace(",", ""))))
    return pairs


def refs_in(text: str, prefixes: tuple[str, ...] = ("ISS", "ACT")) -> set[str]:
    return {r for r in _REF.findall(text) if r.split("-")[0] in prefixes}
