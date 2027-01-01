from __future__ import annotations

import json
from dataclasses import replace

import pytest
from pydantic import BaseModel, Field

from ai.client.client import AIClient, AIRequest
from ai.client.fake import FakeTransport
from ai.client.limiter import RateLimiter
from ai.client.runlog import JsonlRunLog, MemoryRunLog
from ai.client.schema import to_strict_schema
from ai.common.errors import (
    AIDisabled,
    AIInputTooLarge,
    AIInvalidReply,
    AINotConfigured,
    AIRateLimited,
    AITimeout,
    ReplyRejected,
)
from ai.risk_control_drafter.models import RiskControlDraft


class Reply(BaseModel):
    answer: str
    score: int = Field(ge=1, le=5)


def request(validator=None, version=1) -> AIRequest[Reply]:
    return AIRequest(
        feature="demo", system="sys", user="usr", schema=Reply, prompt_name="demo",
        prompt_version=version, model="m", record_type="thing", record_id="r1", user_id="u1",
        validator=validator,
    )  # fmt: skip


GOOD = {"answer": "yes", "score": 4}


def test_success_is_logged(make_client):
    client, transport, runlog = make_client([GOOD])
    result = client.generate(request())
    assert result.value.answer == "yes" and result.attempts == 1
    run = runlog.runs[0]
    assert (run.result, run.feature, run.record_id, run.user_id, run.prompt_version) == (
        "ok", "demo", "r1", "u1", 1)  # fmt: skip
    assert run.disposition == "pending" and run.input_tokens > 0 and run.raw_output


def test_invalid_reply_gets_one_retry_with_the_reason(make_client):
    client, transport, runlog = make_client(["not json", GOOD])
    result = client.generate(request())
    assert result.attempts == 2 and len(transport.calls) == 2
    retry_messages = transport.calls[1].messages
    assert retry_messages[-1]["role"] == "user" and "rejected" in retry_messages[-1]["content"]
    assert runlog.runs[0].result == "ok"


def test_schema_violation_is_caught_on_the_way_in(make_client):
    client, transport, _ = make_client([{"answer": "x", "score": 9}, GOOD])
    assert client.generate(request()).value.score == 4  # score 9 was rejected, retry fixed it


def test_two_invalid_replies_raise_and_log_failure(make_client):
    client, transport, runlog = make_client(["nope", "still nope"])
    with pytest.raises(AIInvalidReply):
        client.generate(request())
    assert len(transport.calls) == 2 and runlog.runs[0].result == "failed"


def test_validator_rejection_triggers_the_same_retry(make_client):
    def must_be_5(r: Reply):
        if r.score != 5:
            raise ReplyRejected("score must be 5")

    client, transport, _ = make_client([GOOD, {"answer": "yes", "score": 5}])
    assert client.generate(request(validator=must_be_5)).value.score == 5
    assert "score must be 5" in transport.calls[1].messages[-1]["content"]


def test_rate_limit_waits_as_told_then_retries(make_client, sleeps):
    client, transport, _ = make_client([AIRateLimited(7.0), GOOD])
    client.generate(request())
    assert sleeps == [7.0] and len(transport.calls) == 2


def test_rate_limit_gives_up_after_two_retries(make_client, sleeps):
    client, transport, runlog = make_client([AIRateLimited(1), AIRateLimited(1), AIRateLimited(1)])
    with pytest.raises(AIRateLimited):
        client.generate(request())
    assert len(transport.calls) == 3  # first try + 2 retries
    assert runlog.runs[0].result == "rate_limited"


def test_timeout_is_not_retried(make_client):
    client, transport, runlog = make_client([AITimeout("slow"), GOOD])
    with pytest.raises(AITimeout):
        client.generate(request())
    assert len(transport.calls) == 1 and runlog.runs[0].result == "failed"


def test_kill_switch_and_missing_key(settings):
    off = AIClient(replace(settings, enabled=False), transport=FakeTransport([GOOD]))
    with pytest.raises(AIDisabled):
        off.generate(request())
    no_key = AIClient(replace(settings, groq_api_key=""), runlog=MemoryRunLog())
    assert not no_key.ready
    with pytest.raises(AINotConfigured) as exc:
        no_key.generate(request())
    assert exc.value.user_message == "AI is not set up"


def test_cache_skips_the_model_and_respects_prompt_version(make_client):
    client, transport, runlog = make_client([GOOD, GOOD], cache_enabled=True)
    first = client.generate(request())
    second = client.generate(request())
    assert len(transport.calls) == 1 and second.cached and not first.cached
    client.generate(request(version=2))  # new prompt version must miss
    assert len(transport.calls) == 2


def test_invalid_replies_are_never_cached(make_client):
    client, transport, _ = make_client(["bad", "bad", GOOD], cache_enabled=True)
    with pytest.raises(AIInvalidReply):
        client.generate(request())
    client.generate(request())
    assert len(transport.calls) == 3


def test_disposition_is_recorded(make_client):
    client, _, runlog = make_client([GOOD])
    result = client.generate(request())
    client.record_disposition(result.run_id, "accepted", "u1")
    assert runlog.get(result.run_id).disposition == "accepted"
    with pytest.raises(ValueError):
        client.record_disposition(result.run_id, "maybe")


def test_jsonl_runlog_merges_dispositions(tmp_path, make_client):
    log = JsonlRunLog(tmp_path / "x" / "runs.jsonl")
    client, _, _ = make_client([GOOD])
    client.runlog = log
    result = client.generate(request())
    log.set_disposition(result.run_id, "edited", "u1")
    (row,) = log.load()
    assert row["disposition"] == "edited" and row["result"] == "ok"


def test_strict_schema_shape():
    schema = to_strict_schema(RiskControlDraft)
    text = json.dumps(schema)
    assert "$ref" not in text and "$defs" not in text
    for banned in ("minItems", "maxItems", "minimum", "maximum", "maxLength"):
        assert banned not in text
    risk = schema["properties"]["risks"]["items"]
    assert risk["additionalProperties"] is False
    assert set(risk["required"]) == set(risk["properties"])
    assert "title" in risk["properties"]  # a field called 'title' must survive the cleaning
    assert (
        schema["properties"]["controls"]["items"]["properties"]["frequency"]["enum"][0] == "Annual"
    )


def test_limiter_waits_for_the_token_window():
    now = [0.0]
    waits: list[float] = []

    def sleep(s):
        waits.append(s)
        now[0] += s

    limiter = RateLimiter(30, 8000, clock=lambda: now[0], sleep=sleep)
    limiter.acquire(5000)
    limiter.acquire(2500)
    assert waits == []
    limiter.acquire(2500)  # would be 10,000 in the same minute
    assert waits and now[0] >= 60
    with pytest.raises(AIInputTooLarge):
        limiter.acquire(9000)


def test_limiter_settle_replaces_the_estimate():
    now = [0.0]
    limiter = RateLimiter(30, 8000, clock=lambda: now[0], sleep=lambda s: None)
    ticket = limiter.acquire(7000)
    ticket.settle(500)
    limiter.acquire(7000)  # fits because the first call really used 500


def test_groq_transport_sends_strict_json_schema_and_maps_errors():
    """No network: swap the SDK client for a stub and check what would be sent."""
    import groq
    import httpx

    from ai.client.transport import ChatCall, GroqTransport

    seen = {}

    class Usage:
        prompt_tokens, completion_tokens = 11, 7

    class Msg:
        content = '{"answer": "yes", "score": 4}'

    class Choice:
        message = Msg()

    class Response:
        usage = Usage()
        choices = [Choice()]

    class Completions:
        def __init__(self, outcome):
            self.outcome = outcome

        def create(self, **kwargs):
            seen.update(kwargs)
            if isinstance(self.outcome, Exception):
                raise self.outcome
            return self.outcome

    class Chat:
        def __init__(self, outcome):
            self.completions = Completions(outcome)

    class Stub:
        def __init__(self, outcome):
            self.chat = Chat(outcome)

    transport = GroqTransport("k", timeout_s=30, temperature=0.2, reasoning_effort="low")
    call = ChatCall("openai/gpt-oss-120b", [{"role": "user", "content": "hi"}],
                    to_strict_schema(Reply), "Reply", 500)  # fmt: skip
    transport._client = Stub(Response())
    reply = transport.chat(call)
    assert (reply.input_tokens, reply.output_tokens) == (11, 7)
    rf = seen["response_format"]["json_schema"]
    assert rf["strict"] is True and rf["schema"]["additionalProperties"] is False
    assert seen["max_completion_tokens"] == 500 and seen["extra_body"] == {
        "reasoning_effort": "low"
    }

    request = httpx.Request("POST", "https://api.groq.com/x")
    limited = groq.RateLimitError(
        "slow down",
        response=httpx.Response(429, headers={"retry-after": "12"}, request=request),
        body=None,
    )
    transport._client = Stub(limited)
    with pytest.raises(AIRateLimited) as exc:
        transport.chat(call)
    assert exc.value.retry_after == 12.0
    transport._client = Stub(groq.APITimeoutError(request=request))
    with pytest.raises(AITimeout):
        transport.chat(call)


def test_a_daily_limit_fails_at_once_instead_of_waiting(make_client, sleeps):
    client, transport, runlog = make_client([AIRateLimited(3600.0), GOOD])
    with pytest.raises(AIRateLimited) as exc:
        client.generate(request())
    assert sleeps == [] and len(transport.calls) == 1 and "60 minutes" in str(exc.value)
    assert runlog.runs[0].result == "rate_limited"


def test_waits_are_reported(make_client):
    client, _, _ = make_client([AIRateLimited(7.0), GOOD])
    seen = []
    client.on_wait = lambda seconds, why: seen.append(seconds)
    client.generate(request())
    assert seen == [7.0]
