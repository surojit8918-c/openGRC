"""Edge cases and damaged or invalid input. Nothing here calls Groq."""

from __future__ import annotations

import groq
import httpx
import pytest
from pydantic import BaseModel, ValidationError

from ai.action_checker import ActionChecker, SubmissionInput
from ai.client.cache import cache_key
from ai.client.client import AIRequest
from ai.client.runlog import AIRun, JsonlRunLog
from ai.client.transport import ChatCall, GroqTransport
from ai.common.errors import (
    AIInvalidReply,
    AIRateLimited,
    AIRejectedJSON,
    AIUnavailable,
)
from ai.evidence_checker import EvidenceChecker, EvidenceFile, SampleInput
from ai.evidence_checker.feature import unique_names
from ai.issue_writer import FailedTestInput
from tests.conftest import AUDITOR


class Reply(BaseModel):
    answer: str


GOOD = {"answer": "yes"}


def request():
    return AIRequest(feature="demo", system="s", user="u", schema=Reply, prompt_name="demo",
                     prompt_version=1, model="m")  # fmt: skip


@pytest.mark.parametrize("header", [-5.0, float("nan"), float("inf"), None])
def test_unusable_retry_after_uses_the_default_backoff(make_client, sleeps, header):
    client, _, _ = make_client([AIRateLimited(header), GOOD])
    if header == float("inf"):  # an endless wait counts as a used-up limit
        with pytest.raises(AIRateLimited):
            client.generate(request())
        return
    assert client.generate(request()).value.answer == "yes"
    assert sleeps == [2.0]


@pytest.mark.parametrize("damaged", ['{"oops": 1}', "[]", "null", '{"text": 5}', "not json", ""])
def test_damaged_cache_entry_is_a_miss_and_gets_rewritten(make_client, settings, damaged):
    client, transport, _ = make_client([GOOD], cache_enabled=True)
    settings.cache_dir.mkdir(parents=True)
    path = settings.cache_dir / f"{cache_key('demo', '1', 'm', 'Reply', 's', 'u')}.json"
    path.write_text(damaged, encoding="utf-8")
    assert client.generate(request()).value.answer == "yes"
    assert client.generate(request()).cached and len(transport.calls) == 1


def test_cache_write_failure_does_not_lose_the_reply(make_client):
    client, _, runlog = make_client([GOOD], cache_enabled=True)

    def full_disk(*_args):
        raise OSError("No space left on device")

    client.cache.put = full_disk
    assert client.generate(request()).value.answer == "yes"
    assert runlog.runs[0].result == "ok"


def test_unforeseen_errors_are_logged_and_shown_as_unavailable(make_client):
    client, _, runlog = make_client([GOOD])

    def broken(_tokens):
        raise RuntimeError("boom")

    client.limiter.acquire = broken
    with pytest.raises(AIUnavailable):
        client.generate(request())
    assert runlog.runs[0].result == "failed" and "boom" in runlog.runs[0].error


def a_run(run_id):
    return AIRun(run_id, "f", "", "", "m", 1, 1, 1, 1, "ok", "{}", "u")


def test_half_written_log_line_loses_only_itself(tmp_path):
    log = JsonlRunLog(tmp_path / "runs.jsonl")
    log.record(a_run("1"))
    with log.path.open("a", encoding="utf-8") as fh:
        fh.write('{"event": "ru')  # the process died here
    log.record(a_run("2"))
    log.set_disposition("2", "accepted")
    rows = log.load()
    assert [r["run_id"] for r in rows] == ["1", "2"] and rows[1]["disposition"] == "accepted"


def test_groq_json_rejection_gets_one_retry(make_client):
    client, transport, _ = make_client([AIRejectedJSON("bad"), GOOD])
    assert client.generate(request()).attempts == 2 and len(transport.calls) == 2
    client, _, runlog = make_client([AIRejectedJSON("bad"), AIRejectedJSON("bad")])
    with pytest.raises(AIInvalidReply):
        client.generate(request())
    assert runlog.runs[0].result == "failed"


@pytest.mark.parametrize(
    ("code", "expected"), [("json_validate_failed", AIRejectedJSON), ("other", AIUnavailable)]
)
def test_transport_tells_a_json_rejection_from_other_400s(code, expected):
    response = httpx.Response(400, request=httpx.Request("POST", "https://api.groq.com/x"))
    error = groq.BadRequestError("bad request", response=response, body={"error": {"code": code}})

    class Completions:
        def create(self, **_kwargs):
            raise error

    transport = GroqTransport("k", timeout_s=30, temperature=0.2, reasoning_effort="low")
    transport._client = type("C", (), {"chat": type("H", (), {"completions": Completions()})()})()
    with pytest.raises(expected):
        transport.chat(ChatCall("m", [], {}, "Reply", 10))


def test_repeated_file_names_are_made_unique():
    files = [EvidenceFile(name=n, text=n) for n in ["a.eml", "A.eml", "a_2.eml", "note", "note"]]
    assert [f.name for f in unique_names(files)] == [
        "a.eml",
        "A_3.eml",
        "a_2.eml",
        "note",
        "note_2",
    ]


def test_quote_from_the_second_file_of_the_same_name_is_found(make_client):
    reply = {"results": [{"attribute_number": 1, "verdict": "Pass", "quote": "approved on 4 March",
                          "source_file": "approval.eml", "reason": "r"}]}  # fmt: skip
    client, _, _ = make_client([reply])
    files = [EvidenceFile(name="approval.eml", text="approved on 4 March"),
             EvidenceFile(name="approval.eml", text="something else")]  # fmt: skip
    cell = (
        EvidenceChecker(client)
        .run(AUDITOR, SampleInput(sample_ref="1", attributes=["a"], files=files))
        .cells[0]
    )
    assert (cell.verdict, cell.source_file) == ("Pass", "approval.eml")


def test_action_checker_keeps_both_files_of_the_same_name(make_client):
    reply = {"verdict": "Fixes it", "reason": "r", "still_missing": [],
             "quotes": [{"source_file": "cfg.txt", "quote": "workflow is active"}]}  # fmt: skip
    client, _, _ = make_client([reply])
    data = SubmissionInput(issue_title="t", issue_condition="c", issue_recommendation="r", action_title="a",
                           files=[EvidenceFile(name="cfg.txt", text="workflow is active"),
                                  EvidenceFile(name="cfg.txt", text="old draft")])  # fmt: skip
    assert ActionChecker(client).run(AUDITOR, data).verdict == "Fixes it"


def test_a_sample_without_attributes_is_refused_before_any_call():
    with pytest.raises(ValidationError):
        SampleInput(sample_ref="1", attributes=[])


@pytest.mark.parametrize(
    "change",
    [{"exceptions": []}, {"attributes": []}, {"sample_size": 0},
     {"sample_size": 1, "exceptions": [{"sample_ref": n, "attribute": "a"} for n in "12"]}],
)  # fmt: skip
def test_impossible_failed_test_input_is_refused(change):
    base = {"control_title": "c", "control_owner": "o", "attributes": ["a"], "sample_size": 5,
            "exceptions": [{"sample_ref": "1", "attribute": "a"}]}  # fmt: skip
    FailedTestInput(**base)
    with pytest.raises(ValidationError):
        FailedTestInput(**{**base, **change})
