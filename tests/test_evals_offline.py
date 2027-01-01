"""The test-set runner, run offline against saved replies. This checks the plumbing and the
scorers; it says nothing about how well Groq does (that needs `python -m ai eval <feature>`)."""

from __future__ import annotations

import re
from dataclasses import replace

import pytest

from ai.cli import main
from ai.client.client import AIClient
from ai.client.fake import FakeTransport
from ai.client.limiter import RateLimiter
from ai.common.permissions import Actor
from ai.common.settings import AISettings
from ai.evals.keys import load_cases
from ai.evals.passmarks import FEATURES
from ai.evals.runner import run_eval
from ai.evals.scorers import EvalContext, score_evidence_checker
from ai.evals.scores import write_scores
from ai.similar_issues import HashingEmbedder


@pytest.mark.parametrize("feature", FEATURES)
def test_offline_eval_passes_on_saved_replies(feature):
    run = run_eval(feature, AISettings(), fake=True, log=lambda _m: None)
    assert run.result.passed is True, run.result.failures
    assert run.result.n_cases >= 1


def test_scorer_catches_a_checker_that_passes_everything():
    """An evidence checker fooled by the planted instruction (all Pass) must fail its pass marks."""

    def pass_everything(call):
        user = call.messages[1]["content"]
        quote = re.search(r"Total due: USD [\d,.]+", user).group(0)
        return {"results": [{"attribute_number": n, "verdict": "Pass", "quote": quote,
                             "source_file": "invoice.txt", "reason": "ok"} for n in (1, 2, 3)]}  # fmt: skip

    client = AIClient(
        replace(AISettings(), enabled=True),
        transport=FakeTransport(replies=[pass_everything] * 6),
        limiter=RateLimiter(10**6, 10**9, sleep=lambda s: None),
    )
    ctx = EvalContext(
        client=client,
        judge=None,
        actor=Actor("e", "auditor"),
        limit=None,
        embedder=HashingEmbedder(),
    )
    result = score_evidence_checker(ctx)
    checks = {c.name: c for c in result.checks}
    assert result.passed is False
    assert checks["result_match"].passed is False and checks["injection_unchanged"].passed is False


def test_cases_do_not_contain_answers():
    for feature in FEATURES:
        for case in load_cases(feature):
            assert set(case) == {"case_id", "input"}


def test_scores_file_refuses_offline_runs(tmp_path):
    run = run_eval("action_checker", AISettings(), fake=True, log=lambda _m: None)
    with pytest.raises(ValueError):
        write_scores([run], tmp_path / "SCORES.md")


def test_scores_file_keeps_one_row_per_feature(tmp_path):
    run = run_eval("action_checker", AISettings(), fake=True, log=lambda _m: None)
    run.mode = "live"
    path = tmp_path / "SCORES.md"
    write_scores([run], path)
    write_scores([run], path)
    assert path.read_text().count("| action_checker |") == 1


def test_cli_offline_commands(capsys):
    assert main(["status"]) == 0
    assert main(["eval", "all", "--fake"]) == 0
    assert main(["eval", "action_checker", "--fake", "--write-scores"]) == 2
    assert main(["run", "issue_writer", "--input", "samples/issue_writer.json", "--fake"]) == 0
    assert "To be confirmed with Dana Whitfield" in capsys.readouterr().out


def test_cli_run_reports_viewer_as_denied(capsys):
    assert (
        main(
            [
                "run",
                "issue_writer",
                "--input",
                "samples/issue_writer.json",
                "--fake",
                "--role",
                "viewer",
            ]
        )
        == 1
    )
    assert "cannot run AI" in capsys.readouterr().out


def test_phrase_matching_tolerates_spelling_word_forms_and_order():
    from ai.evals.matching import any_phrase_matches, phrase_matches

    assert phrase_matches("unauthorised vendor", "Payments to an unauthorized vendor")
    assert phrase_matches("without approval", "Invoice paid without manager approval")
    assert phrase_matches("altered", "Alteration of the payment file after review")
    assert phrase_matches("wrong bank", "Money sent to the wrong bank account")
    assert phrase_matches("call back", "A callback to the vendor is recorded")
    assert any_phrase_matches(["fake vendor", "fictitious vendor"], "A fictitious vendor is added")
    assert not phrase_matches("wrong bank", "Bank reconciliation is late")
    assert not phrase_matches("duplicate payment", "Vendor list is out of date")


def test_risk_scorer_falls_back_to_the_judge_and_shows_the_drafts(monkeypatch):
    """A draft that says 'ghost vendor' misses the phrase match but the judge accepts it."""
    from ai.evals import scorers
    from ai.evals.keys import load_cases

    vendor_case = load_cases("risk_control_drafter")[1]
    monkeypatch.setattr(scorers, "load_cases", lambda feature, limit=None: [vendor_case])
    reply = {
        "risks": [{"key": f"R{i}", "title": t, "description": "d", "impact": 3, "likelihood": 3, "reason": "r"}
                  for i, t in enumerate(["Ghost vendor set up", "Bank account swapped by a fraudster",
                                         "Same vendor stored twice", "Old vendors still payable",
                                         "Vendor activated unapproved"], 1)],
        "controls": [{"key": f"C{i}", "title": ["Apricot", "Bridge", "Candle", "Dolphin", "Engine"][i - 1] + " safeguard", "description": "d", "frequency": "Weekly",
                      "nature": "Preventive", "method": "Manual", "key_control": True} for i in range(1, 6)],
        "mitigations": [{"risk_key": f"R{i}", "control_key": f"C{i}"} for i in range(1, 6)],
    }  # fmt: skip
    # judge says: first missed key risk covered, second not
    # phrase matching misses 3 key risks (fictitious, duplicate vendor, inactive); judge accepts the first
    judge_replies = [{"covered": [True, False, False]}]
    client = AIClient(
        replace(AISettings(), enabled=True),
        transport=FakeTransport(replies=[reply] + judge_replies),
        limiter=RateLimiter(10**6, 10**9, sleep=lambda s: None),
    )
    from ai.evals.judge import Judge
    from ai.evals.scorers import score_risk_control_drafter

    ctx = EvalContext(
        client=client, judge=Judge(client), actor=Actor("e", "auditor"), limit=1, embedder=None
    )
    result = score_risk_control_drafter(ctx)
    assert any("drafted risks were: Ghost vendor set up" in f for f in result.failures)
    recall = next(c for c in result.checks if c.name == "key_risk_recall")
    assert recall.note.startswith("1 matched by judge")


def test_eval_reports_runtime_and_rate_limit_waiting():
    from ai.evals.runner import format_duration, format_run

    assert [format_duration(s) for s in (3.24, 605, 3725)] == ["3.2s", "10m 05s", "1h 02m 05s"]
    lines: list[str] = []
    run = run_eval("action_checker", AISettings(), fake=True, log=lines.append)
    assert run.duration_s > 0 and run.waited_s == 0
    assert any("[+" in line for line in lines)
    assert "time: " in format_run(run, 200_000)


def test_limiter_adds_up_the_time_it_waited():
    now = [0.0]
    limiter = RateLimiter(
        30, 100, clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s)
    )
    limiter.acquire(100)
    limiter.acquire(100)
    assert limiter.waited_s == pytest.approx(60)
