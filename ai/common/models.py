"""Models shared by several features."""

from __future__ import annotations

from pydantic import BaseModel, Field


class Labels(BaseModel):
    """The words a project type shows. Prompts and screens use these, never hard-coded words."""

    objective: str = "Objective"
    risk: str = "Risk"
    control: str = "Control"
    control_test: str = "Control test"
    issue: str = "Issue"
    action: str = "Action"

    def prompt_vars(self) -> dict[str, str]:
        out = {}
        for name, value in self.model_dump().items():
            out[f"label_{name}"] = value
            out[f"label_{name}_plural"] = value + "s"
        return out


class RiskBrief(BaseModel):
    title: str
    description: str = ""


class SuggestionBase(BaseModel):
    """Every feature returns a suggestion. Nothing is saved until a person accepts it."""

    run_id: str = ""
    model: str = ""
    prompt_version: int = 0
    warnings: list[str] = Field(default_factory=list)
