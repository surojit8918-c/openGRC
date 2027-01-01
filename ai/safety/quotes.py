"""Rule 4: when the AI quotes evidence, code checks the quote appears word for word.

'Word for word' ignores only differences that text extraction causes: line breaks and
repeated spaces, curly versus straight quotes, and dash styles. Case and wording must match.
"""

from __future__ import annotations

import re
import unicodedata

MIN_QUOTE_CHARS = 8
_TRANSLATE = str.maketrans(
    {
        "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
        "\u2013": "-", "\u2014": "-", "\u2212": "-", "\u00a0": " ",
    }
)  # fmt: skip
_WS = re.compile(r"\s+")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_TRANSLATE)
    return _WS.sub(" ", text).strip()


def quote_in_text(quote: str, text: str) -> bool:
    q = normalize(quote)
    if len(q) < MIN_QUOTE_CHARS:
        return False
    # the quote may not start or end inside a word or a number ("4,820" is not in "14,820")
    before = r"(?<!\w)" + (r"(?<!\d[.,])" if q[0].isdigit() else "") if q[0].isalnum() else ""
    after = r"(?!\w)" + (r"(?![.,]\d)" if q[-1].isdigit() else "") if q[-1].isalnum() else ""
    return re.search(before + re.escape(q) + after, normalize(text)) is not None
