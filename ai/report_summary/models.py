from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ai.common.domain import DEFAULT_SEVERITIES
from ai.common.models import Labels, SuggestionBase


class IssueBrief(BaseModel):
    ref: str  # ISS-1
    title: str
    severity: str
    condition: str
    status: str  # Draft | Open | Closed


class OverdueAction(BaseModel):
    ref: str  # ACT-3
    title: str
    owner: str
    due_date: str
    issue_ref: str = ""


class ProjectSnapshot(BaseModel):
    project_id: str = ""
    project_name: str
    scope: str
    tests_total: int
    tests_effective: int
    tests_ineffective: int
    samples_tested: int
    sample_exceptions: int
    issues: list[IssueBrief]
    overdue_actions: list[OverdueAction] = Field(default_factory=list)
    severities: list[str] = Field(default_factory=lambda: list(DEFAULT_SEVERITIES))
    labels: Labels = Field(default_factory=Labels)


class SummarySentence(BaseModel):
    text: str = Field(description="One sentence")
    issue_refs: list[str] = Field(description="Issue references this sentence rests on, e.g. ISS-2")


class ReportSummary(BaseModel):
    sentences: list[SummarySentence] = Field(description="The summary, 150 to 300 words in total")
    overall_rating: Literal["Satisfactory", "Needs improvement", "Unsatisfactory"]
    rating_reason: str


class ReportSummarySuggestion(SuggestionBase):
    summary: str
    sentences: list[SummarySentence]
    word_count: int
    overall_rating: str
    rating_reason: str
