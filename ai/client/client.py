"""The one module every AI call goes through.

Rules it enforces (requirements, "Rules for every AI feature"):
  1  one client, 30 s timeout, wait and retry at most twice on HTTP 429, then fail clearly
  2  strict JSON schema out, validated again on the way in; one retry on an invalid reply
  9  works with a fake transport so automated tests never call Groq
  10 every call is logged as an AI run
Also: token estimate and pacing under the per-minute limits, and the dev cache.
"""

from __future__ import annotations

import math
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

from ai.client.cache import DiskCache, cache_key
from ai.client.limiter import RateLimiter
from ai.client.runlog import AIRun, JsonlRunLog, RunLog
from ai.client.schema import to_strict_schema
from ai.client.transport import ChatCall, GroqTransport, RawReply, Transport
from ai.client.usage import UsageLedger
from ai.common.errors import (
    AIDisabled,
    AIError,
    AIInvalidReply,
    AINotConfigured,
    AIQuotaExhausted,
    AIRateLimited,
    AIRejectedJSON,
    AIUnavailable,
    ReplyRejected,
)
from ai.common.settings import AISettings
from ai.common.tokens import estimate_tokens

T = TypeVar("T", bound=BaseModel)
RAW_OUTPUT_LIMIT = 20_000


@dataclass
class AIRequest(Generic[T]):
    feature: str
    system: str
    user: str
    schema: type[T]
    prompt_name: str
    prompt_version: int
    model: str
    record_type: str = ""
    record_id: str = ""
    user_id: str = ""
    max_output_tokens: int = 1500
    validator: Callable[[T], None] | None = None  # raise ReplyRejected to trigger the retry
    # Returns a reason to ask once more, or None. Unlike `validator`, a second reply that still
    # has the problem is accepted, and the feature deals with the gap.
    retry_once_if: Callable[[T], str | None] | None = None


@dataclass
class AIResult(Generic[T]):
    value: T
    run_id: str
    model: str
    prompt_version: int
    input_tokens: int
    output_tokens: int
    cached: bool
    attempts: int
    duration_ms: int


def _describe(exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        parts = []
        for err in exc.errors()[:6]:
            loc = ".".join(str(p) for p in err["loc"]) or "reply"
            parts.append(f"{loc}: {err['msg']}")
        return "; ".join(parts)
    return str(exc)


class AIClient:
    def __init__(
        self,
        settings: AISettings,
        transport: Transport | None = None,
        runlog: RunLog | None = None,
        cache: DiskCache | None = None,
        limiter: RateLimiter | None = None,
        sleep: Callable[[float], None] = time.sleep,
        usage: UsageLedger | None = None,
    ):
        self.settings = settings
        self._transport = transport
        # only real Groq calls spend the budget; fake transports pass a ledger if a test needs one
        if usage is None and transport is None:
            usage = UsageLedger(settings.runlog_path.with_name("token_usage.jsonl"))
        self.usage = usage
        self.runlog: RunLog = runlog or JsonlRunLog(settings.runlog_path)
        self.cache = (
            cache
            if cache is not None
            else (DiskCache(settings.cache_dir) if settings.cache_enabled else None)
        )
        self.limiter = limiter or RateLimiter(
            settings.requests_per_minute, settings.tokens_per_minute, sleep=sleep
        )
        self._sleep = sleep
        self._retry_reason = ""
        self.on_wait: Callable[[float, str], None] | None = None
        self.retry_waited_s = 0.0  # time spent waiting after HTTP 429

    # -- status -----------------------------------------------------------------------
    @property
    def ready(self) -> bool:
        return self.settings.enabled and (self._transport is not None or self.settings.configured)

    def _ensure_ready(self) -> Transport:
        if not self.settings.enabled:
            raise AIDisabled("AI is switched off in settings")
        if self._transport is None:
            if not self.settings.configured:
                raise AINotConfigured("GROQ_API_KEY is not set")
            self._transport = GroqTransport(
                self.settings.groq_api_key,
                timeout_s=self.settings.timeout_s,
                temperature=self.settings.temperature,
                reasoning_effort=self.settings.reasoning_effort,
            )
        return self._transport

    def record_disposition(self, run_id: str, disposition: str, user_id: str = "") -> None:
        """Call when a person accepts, edits or discards a suggestion."""
        self.runlog.set_disposition(run_id, disposition, user_id)

    # -- main entry -------------------------------------------------------------------
    def generate(self, req: AIRequest[T]) -> AIResult[T]:
        transport = self._ensure_ready()
        schema_dict = to_strict_schema(req.schema)
        schema_name = req.schema.__name__
        messages = [
            {"role": "system", "content": req.system},
            {"role": "user", "content": req.user},
        ]
        key = cache_key(req.prompt_name, str(req.prompt_version), req.model, schema_name,
                        req.system, req.user)  # fmt: skip
        run_id = str(uuid.uuid4())
        started = time.perf_counter()
        in_tok = out_tok = 0
        raw_text = ""
        attempts = 0
        cached = False
        self._retry_reason = ""
        try:
            if self.cache is not None:
                hit = self.cache.get(key)
                if hit is not None:
                    try:
                        value = req.schema.model_validate_json(hit["text"])
                        if req.validator:
                            req.validator(value)
                        raw_text, cached, attempts = hit["text"], True, 0
                        return self._finish(req, run_id, started, value, raw_text, 0, 0, cached, 0)
                    except ValueError:
                        pass  # stale cache entry (e.g. validator got stricter): call the model

            for attempt in (1, 2):
                attempts = attempt
                try:
                    reply = self._call(transport, req, messages, schema_dict, schema_name)
                except AIRejectedJSON as exc:  # an invalid reply too: same single retry
                    if attempt == 2:
                        raise AIInvalidReply(str(exc)) from exc
                    # usually the reply limit ran out mid-JSON (reasoning counts towards it)
                    req = replace(req, max_output_tokens=req.max_output_tokens * 3 // 2)
                    continue
                in_tok += reply.input_tokens
                out_tok += reply.output_tokens
                raw_text = reply.text
                try:
                    value = req.schema.model_validate_json(reply.text)
                    if req.validator:
                        req.validator(value)
                    if attempt == 1 and req.retry_once_if and (reason := req.retry_once_if(value)):
                        raise ReplyRejected(reason)
                except ValueError as exc:  # ValidationError and ReplyRejected
                    reason = _describe(exc)
                    self._retry_reason = self._retry_reason or reason[:300]
                    if attempt == 2:
                        raise AIInvalidReply(reason) from exc
                    messages = messages + [
                        {"role": "assistant", "content": reply.text},
                        {
                            "role": "user",
                            "content": "Your reply was rejected: "
                            f"{reason}. Return corrected JSON that follows the schema and "
                            "every rule in the instructions. JSON only.",
                        },
                    ]
                    continue
                if self.cache is not None:
                    try:
                        self.cache.put(key, {"text": reply.text})
                    except OSError:
                        pass  # a full or read-only disk must not lose a good reply
                return self._finish(req, run_id, started, value, raw_text, in_tok, out_tok,
                                    cached, attempts)  # fmt: skip
            raise AIInvalidReply("no valid reply")  # pragma: no cover (loop always returns/raises)
        except AIError as exc:
            result = "rate_limited" if isinstance(exc, AIRateLimited) else "failed"
            self._log(req, run_id, started, in_tok, out_tok, result, raw_text or str(exc),
                      cached, str(exc), attempts)  # fmt: skip
            raise
        except Exception as exc:  # anything unforeseen is still logged and shown as unavailable
            self._log(req, run_id, started, in_tok, out_tok, "failed", raw_text or str(exc), cached,
                      f"{type(exc).__name__}: {exc}", attempts)  # fmt: skip
            raise AIUnavailable(f"{type(exc).__name__}: {exc}") from exc

    # -- internals --------------------------------------------------------------------
    def _call(self, transport, req, messages, schema_dict, schema_name) -> RawReply:
        estimate = estimate_tokens(" ".join(m["content"] for m in messages)) + req.max_output_tokens
        call = ChatCall(
            model=req.model,
            messages=messages,
            json_schema=schema_dict,
            schema_name=schema_name,
            max_tokens=req.max_output_tokens,
            meta={
                "feature": req.feature,
                "record_id": req.record_id,
                "record_type": req.record_type,
            },
        )
        if self.usage is not None:
            self.usage.check(req.model, estimate, self.settings.tokens_per_day)
        for retry in range(self.settings.max_rate_limit_retries + 1):
            ticket = self.limiter.acquire(estimate)
            try:
                reply = transport.chat(call)
            except AIRateLimited as exc:
                if exc.retry_after and exc.retry_after > self.settings.max_retry_wait_s:
                    # a long wait means a daily limit: retrying in a minute cannot help
                    raise AIQuotaExhausted(
                        exc.retry_after,
                        f"Groq asks to wait {exc.retry_after / 60:.0f} minutes (daily limit is likely used up)",
                    ) from exc
                if retry == self.settings.max_rate_limit_retries:
                    raise AIRateLimited(
                        exc.retry_after, "Groq rate limit, retries used up"
                    ) from exc
                wait = exc.retry_after
                if wait is None or not math.isfinite(wait) or wait < 0:  # unusable header
                    wait = 2.0 * (retry + 1)
                wait = min(wait, self.settings.max_retry_wait_s)
                if self.on_wait:
                    self.on_wait(wait, "Groq returned 429")
                self._sleep(wait)
                self.retry_waited_s += wait
                continue
            except AIError:
                raise
            except Exception as exc:  # unexpected SDK or network error
                raise AIUnavailable(str(exc)) from exc
            ticket.settle(reply.input_tokens + reply.output_tokens)
            if self.usage is not None:  # rejected replies cost tokens too
                self.usage.add(req.model, reply.input_tokens + reply.output_tokens)
            return reply
        raise AIUnavailable("unreachable")  # pragma: no cover

    def _finish(self, req, run_id, started, value, raw_text, in_tok, out_tok, cached, attempts):
        duration = self._log(
            req, run_id, started, in_tok, out_tok, "ok", raw_text, cached, "", attempts
        )
        return AIResult(value, run_id, req.model, req.prompt_version, in_tok, out_tok, cached,
                        attempts, duration)  # fmt: skip

    def _log(
        self, req, run_id, started, in_tok, out_tok, result, raw, cached, error, attempts=1
    ) -> int:
        duration = int((time.perf_counter() - started) * 1000)
        self.runlog.record(
            AIRun(
                run_id=run_id,
                feature=req.feature,
                record_type=req.record_type,
                record_id=req.record_id,
                model=req.model,
                prompt_version=req.prompt_version,
                input_tokens=in_tok,
                output_tokens=out_tok,
                duration_ms=duration,
                result=result,
                raw_output=raw[:RAW_OUTPUT_LIMIT],
                user_id=req.user_id,
                cached=cached,
                error=error,
                attempts=attempts,
                retry_reason=self._retry_reason,
            )
        )
        return duration
