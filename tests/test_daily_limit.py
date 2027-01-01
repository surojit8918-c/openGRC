from __future__ import annotations

import pytest

from ai.client.client import AIRequest
from ai.client.usage import DAY_S, UsageLedger
from ai.common.errors import AIQuotaExhausted
from tests.test_edge_cases import GOOD, Reply


def request(text="u", model="m"):
    return AIRequest(feature="demo", system="s", user=text, schema=Reply, prompt_name="demo",
                     prompt_version=1, model=model, max_output_tokens=100)  # fmt: skip


def test_a_call_that_would_pass_the_daily_limit_is_never_sent(make_client, tmp_path):
    client, transport, runlog = make_client([GOOD], tokens_per_day=1000)
    client.usage = UsageLedger(tmp_path / "u.jsonl")
    client.usage.add("m", 950)
    with pytest.raises(AIQuotaExhausted) as exc:
        client.generate(request())
    assert transport.calls == [] and "950 of 1,000" in str(exc.value)
    assert runlog.runs[0].result == "rate_limited"
    assert exc.value.user_message == "AI is unavailable, try again"


def test_use_is_recorded_survives_a_restart_and_is_counted_per_model(make_client, tmp_path):
    client, _, _ = make_client([GOOD, GOOD], tokens_per_day=100_000)
    client.usage = UsageLedger(tmp_path / "u.jsonl")
    client.generate(request())
    client.generate(request(model="other"))
    again = UsageLedger(tmp_path / "u.jsonl")
    assert again.used("m") > 0 and again.used("other") > 0 and again.used("none") == 0


def test_cached_replies_cost_nothing_and_still_work_at_the_limit(make_client, tmp_path):
    client, _, _ = make_client([GOOD], tokens_per_day=1000, cache_enabled=True)
    client.usage = UsageLedger(tmp_path / "u.jsonl")
    client.generate(request())
    client.usage.add("m", 10_000)
    before = client.usage.used("m")
    assert client.generate(request()).cached and client.usage.used("m") == before


def test_old_use_drops_out_and_the_wait_is_reported(tmp_path):
    now = [1_000_000.0]
    ledger = UsageLedger(tmp_path / "u.jsonl", clock=lambda: now[0])
    ledger.add("m", 900)
    with pytest.raises(AIQuotaExhausted) as exc:
        ledger.check("m", 200, 1000)
    assert exc.value.retry_after == pytest.approx(DAY_S)
    now[0] += DAY_S + 1
    ledger.check("m", 200, 1000)
    ledger.check("m", 10**9, 0)  # 0 switches the check off


def test_a_damaged_ledger_line_is_skipped(tmp_path):
    ledger = UsageLedger(tmp_path / "u.jsonl")
    ledger.add("m", 5)
    with ledger.path.open("a") as fh:
        fh.write('\n{"at": ')
    ledger.add("m", 7)
    assert ledger.used("m") == 12


def test_a_judge_that_cannot_reply_marks_the_check_as_not_run_and_the_run_goes_on(make_client):
    from ai.common.errors import AIRejectedJSON
    from ai.common.permissions import Actor
    from ai.evals.judge import Judge
    from ai.evals.keys import SAVED_REPLIES, load_cases
    from ai.evals.scorers import EvalContext, score_report_summary

    saved = [
        (SAVED_REPLIES / "report_summary" / f"{c['case_id']}.json").read_text()
        for c in load_cases("report_summary", 2)
    ]
    bad = AIRejectedJSON("ran out")
    client, transport, _ = make_client(
        [saved[0], bad, bad, saved[1], {"readability": 5, "reason": "ok"}]
    )
    result = score_report_summary(EvalContext(client, Judge(client), Actor("e", "auditor"), 2))
    checks = {c.name: c for c in result.checks}
    assert checks["readability"].passed is None and checks["numbers_and_refs_correct"].passed
    assert any("judge gave no usable reply" in f for f in result.failures)
    assert transport.calls[2].max_tokens == transport.calls[1].max_tokens * 3 // 2
