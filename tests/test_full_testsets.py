"""The full test sets: right sizes, valid inputs, complete keys, and runnable end to end."""

from __future__ import annotations

from collections import Counter

import pytest

from ai.common.settings import AISettings
from ai.evals.keys import FULL_DATA, load_cases, load_corpus, load_key
from ai.evals.passmarks import FEATURES, REQUIRED_CASES
from ai.evals.runner import run_eval
from ai.registry import GROQ_FEATURES

SETS = [f for f in FEATURES if f != "evidence_checker"]
pytestmark = pytest.mark.skipif(not FULL_DATA.exists(), reason="run tools/build_full_testsets.py")


@pytest.mark.parametrize("feature", SETS)
def test_set_has_the_required_size_and_a_complete_key(feature):
    cases, key = load_cases(f"{feature}_full"), load_key(f"{feature}_full")
    ids = [c["case_id"] for c in cases]
    assert len(ids) == len(set(ids)) == REQUIRED_CASES[feature]
    assert set(key) == set(ids)
    assert all(set(c) == {"case_id", "input"} for c in cases)  # no answers beside the inputs
    if feature in GROQ_FEATURES:
        for case in cases:
            GROQ_FEATURES[feature].input_model(**case["input"])
    data = load_corpus(f"{feature}_full") if feature == "similar_issues" else cases
    assert "ignore" in str(data).lower()  # planted instruction


def test_similar_queries_point_at_seeded_issues():
    ids = {i["issue_id"] for i in load_corpus("similar_issues_full")}
    assert {k["expected_issue_id"] for k in load_key("similar_issues_full").values()} <= ids


def test_action_set_includes_weak_submissions():
    mix = Counter(k["verdict"] for k in load_key("action_checker_full").values())
    assert min(mix.values()) >= 5


@pytest.mark.parametrize("feature", SETS)
def test_every_full_case_runs_and_is_scored_offline(feature):
    run = run_eval(feature, AISettings(), fake=True, dataset="full", log=lambda _m: None)
    assert run.result.n_cases == REQUIRED_CASES[feature]
    expected = None if feature == "similar_issues" else True  # similar needs the real model
    assert run.result.passed is expected, run.result.failures


def test_a_used_up_daily_limit_stops_the_run_instead_of_failing_cases(make_client):
    from ai.common.errors import AIQuotaExhausted, AIRateLimited
    from ai.common.permissions import Actor
    from ai.evals.scorers import EvalContext, score_action_checker

    client, transport, _ = make_client([AIRateLimited(3600.0)])
    with pytest.raises(AIQuotaExhausted):
        score_action_checker(EvalContext(client, None, Actor("e", "auditor"), None))
    assert len(transport.calls) == 1
