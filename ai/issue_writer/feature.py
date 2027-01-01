"""Issue writer: "Draft issue" when raising an issue from a failed control test."""

from __future__ import annotations

import re

from ai.common.errors import ReplyRejected
from ai.common.feature import Feature
from ai.common.format import bullets, numbered, risks_block, untrusted
from ai.common.permissions import Actor
from ai.issue_writer.models import FailedTestInput, IssueDraft, IssueSuggestion
from ai.safety.injection import clean_fields
from ai.safety.numbers import allowed_from, ratio_pairs, unsupported_numbers
from ai.safety.text import plain


def count_line(data: FailedTestInput) -> str:
    return f"{data.exception_sample_count} of {data.sample_size} samples had at least one exception"


def allowed_numbers(data: FailedTestInput) -> set[str]:
    n, total = data.exception_sample_count, data.sample_size
    allowed = {str(n), str(total), str(len(data.attributes)), str(len(data.exceptions)),
               str(len(data.risks)), str(round(100 * n / total)) + "%"}  # fmt: skip
    allowed.update(str(c) for c in data.per_attribute_counts().values())
    allowed.update(
        allowed_from(
            data.population, data.control_description, data.known_cause, data.control_title,
            *[e.note for e in data.exceptions], *[e.sample_ref for e in data.exceptions],
            *data.attributes, *[r.description for r in data.risks],
        )
    )  # fmt: skip
    return allowed


def make_validator(data: FailedTestInput):
    """Rule 5: counts must match the test. A mismatch blocks the suggestion."""
    n, total = data.exception_sample_count, data.sample_size
    pair_ok = {(n, total)} | {(c, total) for c in data.per_attribute_counts().values()}
    allowed = allowed_numbers(data)
    severities = set(data.severities)

    def check(draft: IssueDraft) -> None:
        if draft.severity not in severities:
            raise ReplyRejected(
                f"severity must be one of {data.severities}, got '{draft.severity}'"
            )
        text = " ".join([draft.title, draft.condition, draft.criteria, draft.cause, draft.effect,
                         draft.recommendation, draft.severity_reason])  # fmt: skip
        bad_pairs = [p for p in ratio_pairs(text) if p not in pair_ok]
        if bad_pairs:
            raise ReplyRejected(
                f"counts do not match the test: {bad_pairs}; the correct count is {n} of {total}"
            )
        if (n, total) not in ratio_pairs(draft.condition):
            raise ReplyRejected(f"the condition must state the count '{n} of {total}'")
        bad = unsupported_numbers(text, allowed)
        if bad:
            where = [
                x.strip()
                for x in re.split(r"(?<=[.!?])\s+", text)
                if unsupported_numbers(x, allowed)
            ]
            raise ReplyRejected(f"numbers not found in the input: {bad}, in: {where[:2]}")

    return check


class IssueWriter(Feature):
    name = "issue_writer"
    prompt_name = "issue_writer"
    schema = IssueDraft
    max_output_tokens = 1800

    def run(self, actor: Actor, data: FailedTestInput) -> IssueSuggestion:
        self.authorize(actor)
        data = data.model_copy(deep=True)
        removed = clean_fields(
            [
                (data, "control_description", "control description"),
                (data, "population", "population"),
            ]
            + [(e, "note", f"note on {e.sample_ref}") for e in data.exceptions]
        )
        facts = "\n".join(
            [
                f"Count line: {count_line(data)}",
                f"Samples with an exception: {data.exception_sample_count}",
                f"Sample size: {data.sample_size}",
                f"Population: {data.population or '(not given)'}",
                f"{data.labels.control} owner: {data.control_owner}",
                "Cause stated in the input: " + (data.known_cause or "none"),
            ]
        )
        control_text = (
            f"Title: {data.control_title}\nDescription: {data.control_description}\n"
            f"Frequency: {data.frequency}\nOwner: {data.control_owner}"
        )
        exceptions = bullets(
            f"{e.sample_ref}: attribute '{e.attribute}'" + (f" - {e.note}" if e.note else "")
            for e in data.exceptions
        )
        variables = {
            **data.labels.prompt_vars(),
            "facts_block": untrusted("FACTS", facts),
            "control_block": untrusted("CONTROL", control_text),
            "risks_block": untrusted("RISKS", risks_block(data.risks)),
            "attributes_block": untrusted("TEST ATTRIBUTES", numbered(data.attributes)),
            "exceptions_block": untrusted("EXCEPTIONS", exceptions),
            "severities": ", ".join(data.severities),
        }
        result = self.call_model(
            actor, variables, record_type="control_test", record_id=data.control_test_id,
            validator=make_validator(data),
        )  # fmt: skip
        fields = plain(result.value.model_dump())
        if not data.known_cause.strip():  # code, not the model, decides when a cause is known
            fields["cause"] = f"To be confirmed with {data.control_owner}"
        return IssueSuggestion(**fields, warnings=removed, **self.run_info(result))
