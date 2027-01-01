"""Base class for the six Groq features.

Every feature follows the same path (data flow level 2, "an AI request"):
  P7.1 check role -> P7.2 build input (labels, delimiters) -> P7.3 call the one client ->
  P7.4 verify (schema, quotes, numbers, references) -> return a suggestion.
P7.5 (a person accepts, edits or discards) happens in the app, which then calls
`client.record_disposition(run_id, ...)`.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import ClassVar

from pydantic import BaseModel

from ai.client.client import AIClient, AIRequest, AIResult
from ai.common.permissions import AI_ROLES, Actor, require_role
from ai.prompts import PromptStore
from ai.safety.delimiters import PREAMBLE


class Feature:
    name: ClassVar[str]
    prompt_name: ClassVar[str]
    schema: ClassVar[type[BaseModel]]
    model_tier: ClassVar[str] = "default"
    max_output_tokens: ClassVar[int] = 1800
    allowed_roles: ClassVar[frozenset[str]] = AI_ROLES

    def __init__(self, client: AIClient, prompts: PromptStore | None = None):
        self.client = client
        self.prompts = prompts or PromptStore()

    def authorize(self, actor: Actor) -> None:
        require_role(actor, self.allowed_roles)

    def call_model(
        self,
        actor: Actor,
        variables: dict[str, object],
        *,
        record_type: str,
        record_id: str,
        validator: Callable | None = None,
        retry_once_if: Callable | None = None,
    ) -> AIResult:
        prompt = self.prompts.get(self.prompt_name).render(untrusted_notice=PREAMBLE, **variables)
        request = AIRequest(
            feature=self.name,
            system=prompt.system,
            user=prompt.user,
            schema=self.schema,
            prompt_name=prompt.name,
            prompt_version=prompt.version,
            model=self.client.settings.model_for(self.model_tier),
            record_type=record_type,
            record_id=record_id,
            user_id=actor.user_id,
            max_output_tokens=self.max_output_tokens,
            validator=validator,
            retry_once_if=retry_once_if,
        )
        return self.client.generate(request)

    @staticmethod
    def run_info(result: AIResult) -> dict[str, object]:
        return {
            "run_id": result.run_id,
            "model": result.model,
            "prompt_version": result.prompt_version,
        }
