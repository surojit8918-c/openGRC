"""Loads test-set inputs and answer keys.

This module and the scorers are the ONLY code allowed to read answer_key/. A test
(tests/test_no_answer_key_leak.py) fails if any prompt file or app module mentions it.
"""

from __future__ import annotations

import json
from pathlib import Path

from ai.common.settings import REPO_ROOT

TESTSETS = REPO_ROOT / "testsets"
ANSWER_KEY = REPO_ROOT / "answer_key"
SAVED_REPLIES = TESTSETS / "saved_replies"


FULL_DATA = REPO_ROOT / "testdata_full"


def _full(name: str) -> str | None:
    """The feature name if `name` is a set kept in testdata_full/, else None."""
    if name.endswith("_full") and not name.startswith("evidence_checker"):
        return name.removesuffix("_full")
    return None


def cases_path(name: str) -> Path:
    feature = _full(name)
    return (
        FULL_DATA / "cases" / f"{feature}_cases.json" if feature else TESTSETS / name / "cases.json"
    )


def load_cases(name: str, limit: int | None = None) -> list[dict]:
    cases = json.loads(cases_path(name).read_text(encoding="utf-8"))
    return cases[:limit] if limit else cases


def load_key(name: str) -> dict:
    feature = _full(name)
    path = (
        FULL_DATA / "answer_key" / f"{feature}_key.json" if feature else ANSWER_KEY / f"{name}.json"
    )
    return json.loads(path.read_text(encoding="utf-8"))


def load_corpus(name: str) -> list[dict]:
    feature = _full(name)
    path = (
        FULL_DATA / "cases" / f"{feature}_corpus.json"
        if feature
        else TESTSETS / name / "corpus.json"
    )
    return json.loads(path.read_text(encoding="utf-8"))
