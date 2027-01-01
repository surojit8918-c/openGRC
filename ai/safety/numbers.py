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
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90, "hundred": 100,
}  # fmt: skip
# "three-way match" and "two-step" are names, not counts
_WORD_RE = re.compile(r"\b(" + "|".join(_WORDS) + r")\b(?!-[a-z])", re.IGNORECASE)
# "one" is a count only directly before something that is counted
_ONE = re.compile(
    r"\bone\s+(?:(?:open|closed|overdue|high|medium|low|critical)\s+)?(?=(?:issue|action|exception|control|sample)\b)",
    re.IGNORECASE,
)


_UNITS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
_TEENS = ["ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
          "eighteen", "nineteen"]  # fmt: skip
_TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
_BELOW_100 = (
    rf"(?:(?:{'|'.join(_TENS)})(?:[- ](?:{'|'.join(_UNITS)}))?|{'|'.join(_TEENS + _UNITS)})"
)
# only compounds: "seventy-five", "one hundred and eighteen". Single words are handled by _WORDS.
_COMPOUND = re.compile(
    rf"\b(?:(?:{'|'.join(_UNITS)})[- ]hundred(?:(?:\s+and)?\s+{_BELOW_100})?"
    rf"|(?:{'|'.join(_TENS)})[- ](?:{'|'.join(_UNITS)}))\b",
    re.IGNORECASE,
)


def _value(words: str) -> int:
    total = 0
    for word in re.split(r"[- ]+", words.lower()):
        if word in _UNITS:
            total += _UNITS.index(word) + 1
        elif word in _TEENS:
            total += _TEENS.index(word) + 10
        elif word in _TENS:
            total += (_TENS.index(word) + 2) * 10
        elif word == "hundred":
            total *= 100
    return total


def words_to_digits(text: str) -> str:
    """Plain hyphens, and spelled-out compound numbers written as digits."""
    text = text.replace("\u2010", "-").replace("\u2011", "-")
    return _COMPOUND.sub(lambda m: str(_value(m.group(0))), text)


def canon(raw: str) -> str:
    """'4,820.00' -> '4820', '$1,000' -> '1000', '12%' -> '12%'."""
    pct = raw.endswith("%")
    s = raw.rstrip("%").lstrip("$").replace(",", "")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s + ("%" if pct else "")


def _strip(text: str) -> str:
    text = _REF.sub(" ", words_to_digits(text))
    return _ISO_DATE.sub(" ", text)


def numbers_in(text: str, *, include_years: bool = False) -> list[str]:
    stripped = _strip(text)
    found = [canon(m.group(0)) for m in _NUM.finditer(stripped)]
    found += [str(_WORDS[m.group(1).lower()]) for m in _WORD_RE.finditer(stripped)]
    found += ["1"] * len(_ONE.findall(stripped))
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


def date_parts(*texts: str) -> set[str]:
    """Day and month numbers of ISO dates, so "4 March" agrees with 2026-03-04."""
    return {str(int(p)) for t in texts for d in _ISO_DATE.findall(t) for p in d.split("-")[1:]}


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
