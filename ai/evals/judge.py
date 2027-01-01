"""LLM judge for the wording checks (rule 8). It scores against the answer key with a written
rubric (ai/evals/rubrics/). Five of its verdicts should be checked by hand each week.

Judge calls go through the same client, so they are cached, paced and logged like any other
call (feature names start with 'judge_').
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field

from ai.client.client import AIClient, AIRequest
from ai.common.format import numbered
from ai.prompts import PromptStore

RUBRICS = Path(__file__).parent / "rubrics"


class AttributeRating(BaseModel):
    number: int = Field(ge=1)
    checkable: bool
    relevant: bool


class TestStepRatings(BaseModel):
    __test__ = False
    ratings: list[AttributeRating]


class IssueScores(BaseModel):
    condition: int = Field(ge=1, le=5)
    criteria: int = Field(ge=1, le=5)
    cause: int = Field(ge=1, le=5)
    effect: int = Field(ge=1, le=5)
    recommendation: int = Field(ge=1, le=5)
    reason: str


class KeyRiskCoverage(BaseModel):
    covered: list[bool]


class Readability(BaseModel):
    readability: int = Field(ge=1, le=5)
    reason: str


class Judge:
    def __init__(
        self, client: AIClient, prompts: PromptStore | None = None, record_to: Path | None = None
    ):
        self.record_to = record_to  # verdicts are kept here for the weekly hand check
        self.client = client
        self.prompts = prompts or PromptStore()

    def _ask(
        self,
        feature: str,
        prompt_name: str,
        rubric: str,
        case_id: str,
        schema,
        validator=None,
        **variables,
    ):
        prompt = self.prompts.get(prompt_name).render(
            rubric=(RUBRICS / rubric).read_text(encoding="utf-8").strip(), **variables
        )
        request = AIRequest(
            feature=feature, system=prompt.system, user=prompt.user, schema=schema,
            prompt_name=prompt.name, prompt_version=prompt.version,
            model=self.client.settings.judge_model, record_type="eval_case", record_id=case_id,
            user_id="judge", max_output_tokens=2000, validator=validator,
        )  # fmt: skip
        value = self.client.generate(request).value
        if self.record_to:
            self.record_to.parent.mkdir(parents=True, exist_ok=True)
            row = {
                "feature": feature,
                "case_id": case_id,
                "asked": prompt.user,
                "verdict": value.model_dump(),
            }
            with self.record_to.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
        return value

    def rate_attributes(self, case_id: str, control_title: str, control_description: str,
                        attributes: list[str]) -> list[AttributeRating]:  # fmt: skip
        reply = self._ask(
            "judge_test_steps", "judge_test_steps", "test_steps.md", case_id, TestStepRatings,
            control_title=control_title, control_description=control_description,
            attributes_block=numbered(attributes),
        )  # fmt: skip
        return reply.ratings

    def score_issue(
        self, case_id: str, facts_block: str, reference: str, draft_block: str
    ) -> IssueScores:
        return self._ask(
            "judge_issue_writer", "judge_issue_writer", "issue_writer.md", case_id, IssueScores,
            facts_block=facts_block, reference=reference, draft_block=draft_block,
        )  # fmt: skip

    def covers_key_risks(self, case_id: str, risks: list[str], key_risks: list[str]) -> list[bool]:
        """Semantic fallback when phrase matching finds no match. One bool per key risk."""
        from ai.common.errors import ReplyRejected

        def same_length(reply: KeyRiskCoverage) -> None:
            if len(reply.covered) != len(key_risks):
                raise ReplyRejected(f"return exactly {len(key_risks)} true/false values")

        return self._ask(
            "judge_key_risks",
            "judge_key_risks",
            "key_risks.md",
            case_id,
            KeyRiskCoverage,
            validator=same_length,
            risks_block=numbered(risks),
            key_block=numbered(key_risks),
        ).covered

    def has_must_haves(self, case_id: str, control: str, attributes: list[str],
                       required: list[str]) -> list[bool]:  # fmt: skip
        from ai.common.errors import ReplyRejected

        def same_length(reply: KeyRiskCoverage) -> None:
            if len(reply.covered) != len(required):
                raise ReplyRejected(f"return exactly {len(required)} true/false values")

        return self._ask(
            "judge_must_have",
            "judge_must_have",
            "must_have.md",
            case_id,
            KeyRiskCoverage,
            validator=same_length,
            control=control,
            attributes_block=numbered(attributes),
            required_block=numbered(required),
        ).covered

    def rate_readability(self, case_id: str, summary: str) -> Readability:
        return self._ask(
            "judge_report_summary", "judge_report_summary", "report_summary.md", case_id,
            Readability, summary=summary,
        )  # fmt: skip
