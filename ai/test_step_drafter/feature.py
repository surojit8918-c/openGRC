"""Test step drafter: "Draft test steps" on a control."""

from __future__ import annotations

import re

from ai.common.errors import AIInvalidReply, ReplyRejected
from ai.common.feature import Feature
from ai.common.format import risks_block, untrusted
from ai.common.permissions import Actor
from ai.safety.claims import WITHHELD, NumberCheck
from ai.safety.injection import clean_fields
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


def _same_check(a: str, b: str) -> bool:
    """One changed word ("tax ID" / "bank account") makes a different check."""
    return set(re.findall(r"\w+", a.lower())) == set(re.findall(r"\w+", b.lower()))


def validate_draft(draft: TestStepDraft) -> None:
    problems = []
    for a in draft.attributes:
        reason = check_attribute(a)
        if reason:
            problems.append(f"attribute '{a[:60]}' {reason}")
    for i, a in enumerate(draft.attributes):
        if any(_same_check(a, b) for b in draft.attributes[:i]):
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
        data = data.model_copy(deep=True)
        removed = clean_fields(
            [(data, "description", "control description")]
            + [(r, "description", "risk description") for r in data.risks]
        )
        control_text = (
            f"Title: {data.title}\nDescription: {data.description}\n"
            f"Frequency: {data.frequency}; nature: {data.nature}; method: {data.method}; "
            f"key control: {'yes' if data.key_control else 'no'}\nOwner: {data.owner_name or 'not given'}"
        )
        variables = {
            **data.labels.prompt_vars(),
            "control_block": untrusted("CONTROL", control_text),
            "risks_block": untrusted("RISKS", risks_block(data.risks)),
        }
        check = NumberCheck(
            data.title, data.description, data.frequency,
            *[f"{r.title} {r.description}" for r in data.risks],
        )  # fmt: skip
        result = self.call_model(
            actor, variables, record_type="control", record_id=data.control_id,
            validator=validate_draft,
            retry_once_if=lambda d: (
                f"these use numbers that are not in the input: {bad[:3]}"
                if (bad := [a for a in d.attributes if check.bad(a)])
                else None
            ),
        )  # fmt: skip
        draft = result.value
        fields = plain(draft.model_dump())
        warnings = list(removed)
        kept = [a for a in fields["attributes"] if not check.bad(a)]
        if len(kept) < len(fields["attributes"]):
            if len(kept) < 2:  # a mismatch blocks the suggestion
                raise AIInvalidReply("the attributes use numbers that are not in the control")
            warnings.append("An attribute was removed: it used a number that is not in the control")
            fields["attributes"] = kept
        fields["evidence_to_request"] = [
            e for e in fields["evidence_to_request"] if not check.bad(e)
        ]
        if check.bad(fields["population_description"]):
            warnings.append("The population description used a number that is not in the control")
            fields["population_description"] = WITHHELD
        return TestStepSuggestion(**fields, warnings=warnings, **self.run_info(result))
