from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ai.common.models import Labels, SuggestionBase
from ai.evidence_checker.models import EvidenceFile

ActionVerdict = Literal["Fixes it", "Partly fixes it", "Does not fix it"]


class SubmissionInput(BaseModel):
    action_id: str = ""
    issue_title: str
    issue_condition: str
    issue_recommendation: str
    action_title: str
    action_description: str = ""
    owner_note: str = ""
    files: list[EvidenceFile] = Field(default_factory=list)
    labels: Labels = Field(default_factory=Labels)


class ActionQuote(BaseModel):
    source_file: str = Field(description="File name")
    quote: str = Field(description="Exact words copied from that file")


class ActionCheck(BaseModel):
    verdict: ActionVerdict
    reason: str
    quotes: list[ActionQuote] = Field(max_length=4, description="Up to 4 supporting quotes")
    still_missing: list[str] = Field(description="What the owner must still show; empty if fixed")


class VerifiedQuote(ActionQuote):
    verified: bool = True


class ActionCheckSuggestion(SuggestionBase):
    verdict: ActionVerdict
    reason: str
    quotes: list[VerifiedQuote]
    still_missing: list[str]
    unsupported_quotes: list[ActionQuote] = Field(default_factory=list)
