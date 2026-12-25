"""Loads test-set inputs and answer keys.

This module and the scorers are the ONLY code allowed to read answer_key/. A test
(tests/test_no_answer_key_leak.py) fails if any prompt file or app module mentions it.
"""

from __future__ import annotations

import json

from ai.common.settings import REPO_ROOT

TESTSETS = REPO_ROOT / "testsets"
ANSWER_KEY = REPO_ROOT / "answer_key"
SAVED_REPLIES = TESTSETS / "saved_replies"


def load_cases(feature: str, limit: int | None = None) -> list[dict]:
    cases = json.loads((TESTSETS / feature / "cases.json").read_text(encoding="utf-8"))
    return cases[:limit] if limit else cases


def load_key(feature: str) -> dict:
    return json.loads((ANSWER_KEY / f"{feature}.json").read_text(encoding="utf-8"))


def load_corpus(feature: str) -> list[dict]:
    return json.loads((TESTSETS / feature / "corpus.json").read_text(encoding="utf-8"))
