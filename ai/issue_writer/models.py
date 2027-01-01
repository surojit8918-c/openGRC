from __future__ import annotations

from pydantic import BaseModel, Field, computed_field, model_validator

from ai.common.domain import DEFAULT_SEVERITIES
from ai.common.models import Labels, RiskBrief, SuggestionBase


class ExceptionItem(BaseModel):
    sample_ref: str
    attribute: str
    note: str = ""


class FailedTestInput(BaseModel):
    control_test_id: str = ""
    control_title: str
    control_description: str = ""
    control_owner: str  # business user who owns the control
    frequency: str = ""
    risks: list[RiskBrief] = Field(default_factory=list)
    attributes: list[str] = Field(min_length=1)
    exceptions: list[ExceptionItem] = Field(min_length=1)
    population: str = ""
    sample_size: int = Field(ge=1)
    known_cause: str = ""  # only set when the input really shows a cause
    severities: list[str] = Field(default_factory=lambda: list(DEFAULT_SEVERITIES))
    labels: Labels = Field(default_factory=Labels)

    @model_validator(mode="after")
    def _counts_are_possible(self):
        if self.exception_sample_count > self.sample_size:
            raise ValueError(
                f"{self.exception_sample_count} samples have exceptions but the sample size is {self.sample_size}"
            )
        return self

    @computed_field  # type: ignore[prop-decorator]
    @property
    def exception_sample_count(self) -> int:
        return len({e.sample_ref for e in self.exceptions})

    def per_attribute_counts(self) -> dict[str, int]:
        out: dict[str, set[str]] = {}
        for e in self.exceptions:
            out.setdefault(e.attribute, set()).add(e.sample_ref)
        return {k: len(v) for k, v in out.items()}


class IssueDraft(BaseModel):
    title: str = Field(max_length=120)
    condition: str = Field(description="What was found; starts with the count line from FACTS")
    criteria: str
    cause: str = Field(
        description="Only if the input states a cause; else 'To be confirmed with <owner>'"
    )
    effect: str
    recommendation: str
    severity: str = Field(description="One of the allowed severities, exactly as written")
    severity_reason: str


class IssueSuggestion(SuggestionBase):
    title: str
    condition: str
    criteria: str
    cause: str
    effect: str
    recommendation: str
    severity: str
    severity_reason: str
