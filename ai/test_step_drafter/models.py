from __future__ import annotations

from pydantic import BaseModel, Field

from ai.common.models import Labels, RiskBrief, SuggestionBase


class ControlInput(BaseModel):
    control_id: str = ""
    title: str
    description: str
    frequency: str = "As needed"
    nature: str = "Preventive"
    method: str = "Manual"
    owner_name: str = ""
    key_control: bool = False
    risks: list[RiskBrief] = Field(default_factory=list)
    labels: Labels = Field(default_factory=Labels)


class TestStepDraft(BaseModel):
    __test__ = False  # not a pytest class

    attributes: list[str] = Field(
        min_length=2,
        max_length=6,
        description="2 to 6 yes/no checks a document can answer, each under 200 characters",
    )
    evidence_to_request: list[str] = Field(
        min_length=1, max_length=8, description="Documents to ask for per sample"
    )
    population_description: str = Field(description="One sentence: what samples are drawn from")


class TestStepSuggestion(SuggestionBase):
    __test__ = False

    attributes: list[str]
    evidence_to_request: list[str]
    population_description: str
