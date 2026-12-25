"""Test step drafter: "Draft test steps" on a control."""

from __future__ import annotations

import re

from ai.common.errors import ReplyRejected
from ai.common.feature import Feature
from ai.common.format import risks_block, untrusted
from ai.common.permissions import Actor
from ai.safety.similarity import is_duplicate
from ai.safety.text import plain
from ai.test_step_drafter.models import ControlInput, TestStepDraft, TestStepSuggestion

MAX_ATTRIBUTE_CHARS = 200
_BAD_START = re.compile(
    r"^(assess|evaluate|review|consider|determine|ensure|verify that adequate|check whether adequate)\b",
    re.IGNORECASE,
)
_VAGUE = re.compile(
    r"\b(adequate|adequately|appropriate|appropriately|sufficient|sufficiently)\b", re.I
)


def check_attribute(text: str) -> str | None:
    """Return a reason if the attribute is not a yes/no check a document can answer."""
    t = text.strip()
    if len(t) > MAX_ATTRIBUTE_CHARS:
        return f"over {MAX_ATTRIBUTE_CHARS} characters"
    if _BAD_START.match(t):
        return "starts with a judgement verb (assess, evaluate, review, ...)"
    if _VAGUE.search(t):
        return "uses a vague word (adequate, appropriate, sufficient)"
    if len(t) < 8:
        return "too short to be a check"
    return None


def validate_draft(draft: TestStepDraft) -> None:
    problems = []
    for a in draft.attributes:
        reason = check_attribute(a)
        if reason:
            problems.append(f"attribute '{a[:60]}' {reason}")
    for i, a in enumerate(draft.attributes):
        if any(is_duplicate(a, b, 0.9) for b in draft.attributes[:i]):
            problems.append(f"attribute '{a[:60]}' repeats an earlier one")
    if problems:
        raise ReplyRejected(
            "each attribute must be a yes/no check a document can answer: " + "; ".join(problems)
        )


class TestStepDrafter(Feature):
    __test__ = False

    name = "test_step_drafter"
    prompt_name = "test_step_drafter"
    schema = TestStepDraft
    max_output_tokens = 1200

    def run(self, actor: Actor, data: ControlInput) -> TestStepSuggestion:
        self.authorize(actor)
        control_text = (
            f"Title: {data.title}\nDescription: {data.description}\n"
            f"Frequency: {data.frequency}; nature: {data.nature}; method: {data.method}"
        )
        variables = {
            **data.labels.prompt_vars(),
            "control_block": untrusted("CONTROL", control_text),
            "risks_block": untrusted("RISKS", risks_block(data.risks)),
        }
        result = self.call_model(
            actor, variables, record_type="control", record_id=data.control_id,
            validator=validate_draft,
        )  # fmt: skip
        draft = result.value
        return TestStepSuggestion(**plain(draft.model_dump()), **self.run_info(result))
