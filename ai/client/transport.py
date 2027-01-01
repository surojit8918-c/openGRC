"""Transports do one thing: send messages, return text and token counts.

GroqTransport is the only place that imports the groq SDK. Everything else (retries,
validation, logging, limits) lives in AIClient so the fake transport exercises it all.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from ai.common.errors import AIRateLimited, AIRejectedJSON, AITimeout, AIUnavailable


@dataclass
class RawReply:
    text: str
    input_tokens: int
    output_tokens: int


@dataclass
class ChatCall:
    model: str
    messages: list[dict[str, str]]
    json_schema: dict[str, Any]
    schema_name: str
    max_tokens: int
    meta: dict[str, Any] = field(default_factory=dict)


class Transport(Protocol):
    def chat(self, call: ChatCall) -> RawReply: ...


def _retry_after(exc: Exception) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if headers is None:
        return None
    value = headers.get("retry-after")
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


class GroqTransport:
    def __init__(
        self, api_key: str, *, timeout_s: float, temperature: float, reasoning_effort: str
    ):
        from groq import Groq

        # max_retries=0: AIClient owns retry behaviour so it can be tested and logged.
        self._client = Groq(api_key=api_key, timeout=timeout_s, max_retries=0)
        self._temperature = temperature
        self._reasoning_effort = reasoning_effort

    def chat(self, call: ChatCall) -> RawReply:
        import groq

        extra: dict[str, Any] = {}
        if self._reasoning_effort:
            extra["extra_body"] = {"reasoning_effort": self._reasoning_effort}
        try:
            response = self._client.chat.completions.create(
                model=call.model,
                messages=call.messages,
                temperature=self._temperature,
                max_completion_tokens=call.max_tokens,
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": call.schema_name,
                        "strict": True,
                        "schema": call.json_schema,
                    },
                },
                **extra,
            )
        except groq.RateLimitError as exc:
            raise AIRateLimited(_retry_after(exc)) from exc
        except groq.APITimeoutError as exc:
            raise AITimeout("Groq call timed out") from exc
        except groq.APIStatusError as exc:
            if exc.status_code == 400 and "json_validate_failed" in f"{exc} {exc.body}":
                raise AIRejectedJSON(
                    f"Groq could not produce JSON matching the schema: {str(exc)[:250]}"
                ) from exc
            raise AIUnavailable(f"Groq error: {exc}") from exc
        except groq.APIConnectionError as exc:
            raise AIUnavailable(f"Groq error: {exc}") from exc

        usage = response.usage
        return RawReply(
            text=response.choices[0].message.content or "",
            input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            output_tokens=getattr(usage, "completion_tokens", 0) or 0,
        )
