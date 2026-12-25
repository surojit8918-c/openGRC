from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from ai.common.models import Labels, SuggestionBase

Frequency = Literal[
    "Annual", "Quarterly", "Monthly", "Weekly", "Daily", "Many times a day", "As needed"
]


# ---- input (what the app sends) -------------------------------------------------------
class ExistingItem(BaseModel):
    ref: str
    title: str


class ObjectiveInput(BaseModel):
    objective_id: str = ""
    objective_title: str
    process_description: str
    labels: Labels = Field(default_factory=Labels)
    existing_risks: list[ExistingItem] = Field(default_factory=list)
    existing_controls: list[ExistingItem] = Field(default_factory=list)


# ---- model reply (strict schema sent to Groq) -----------------------------------------
class DraftRisk(BaseModel):
    key: str = Field(description="Unique short key: R1, R2, ...")
    title: str = Field(max_length=120, description="Short risk title")
    description: str = Field(description="What could go wrong and why it matters")
    impact: int = Field(ge=1, le=5, description="Impact from 1 to 5")
    likelihood: int = Field(ge=1, le=5, description="Likelihood from 1 to 5")
    reason: str = Field(description="One-line reason for the ratings")


class DraftControl(BaseModel):
    key: str = Field(description="Unique short key: C1, C2, ...")
    title: str = Field(max_length=120, description="Short control title")
    description: str = Field(description="What the business does")
    frequency: Frequency
    nature: Literal["Preventive", "Detective"]
    method: Literal["Manual", "Automated"]
    key_control: bool = Field(description="True if this is a key control")


class DraftMitigation(BaseModel):
    risk_key: str = Field(description="Key of the risk, e.g. R1")
    control_key: str = Field(description="Key of the control that covers it, e.g. C2")


class RiskControlDraft(BaseModel):
    risks: list[DraftRisk] = Field(min_length=5, max_length=10, description="5 to 10 risks")
    controls: list[DraftControl] = Field(
        min_length=5, max_length=12, description="5 to 12 controls"
    )
    mitigations: list[DraftMitigation] = Field(
        description="Which control covers which risk. Every risk needs at least one."
    )

    @model_validator(mode="after")
    def _consistent(self):
        rk = [r.key for r in self.risks]
        ck = [c.key for c in self.controls]
        if len(set(rk)) != len(rk) or len(set(ck)) != len(ck):
            raise ValueError("keys must be unique")
        for m in self.mitigations:
            if m.risk_key not in rk or m.control_key not in ck:
                raise ValueError(f"mitigation {m.risk_key}/{m.control_key} uses an unknown key")
        uncovered = set(rk) - {m.risk_key for m in self.mitigations}
        if uncovered:
            raise ValueError(f"every risk needs a control; not covered: {sorted(uncovered)}")
        return self


# ---- suggestion (what the app shows; nothing is saved until accepted) -----------------
class SuggestedRisk(DraftRisk):
    score: int
    rating: str


class SuggestedMitigation(BaseModel):
    risk_key: str
    control_key: str = ""  # a controls[].key from this draft
    existing_control_ref: str = ""  # or an existing control, e.g. C-3


class DroppedItem(BaseModel):
    kind: Literal["risk", "control"]
    title: str
    reason: str


class RiskControlSuggestion(SuggestionBase):
    risks: list[SuggestedRisk]
    controls: list[DraftControl]
    mitigations: list[SuggestedMitigation]
    dropped: list[DroppedItem] = Field(default_factory=list)
