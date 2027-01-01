from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ai.common.models import Labels, SuggestionBase

Verdict = Literal["Pass", "Exception", "Can't tell"]


class EvidenceFile(BaseModel):
    name: str
    text: str = ""  # extracted text; images and unreadable files arrive empty


class SampleInput(BaseModel):
    sample_id: str = ""
    sample_ref: str
    attributes: list[str] = Field(min_length=1)
    files: list[EvidenceFile] = Field(default_factory=list)
    control_title: str = ""
    labels: Labels = Field(default_factory=Labels)


class AttributeResult(BaseModel):
    attribute_number: int = Field(
        ge=1, strict=True, description="Number of the attribute, starting at 1"
    )  # strict: "1", 1.0 and true are not attribute numbers
    verdict: Verdict
    quote: str = Field(description="Exact words copied from the file; empty for Can't tell")
    source_file: str = Field(description="File name the quote came from; empty for Can't tell")
    reason: str = Field(description="One line")


class EvidenceCheck(BaseModel):
    results: list[AttributeResult] = Field(description="One result per attribute")


class CellSuggestion(BaseModel):
    """One suggestion for one cell of the samples grid."""

    attribute_number: int
    attribute: str
    verdict: Verdict
    quote: str = ""
    source_file: str = ""
    reason: str = ""
    unsupported: bool = False  # the AI gave a verdict but its quote was not found


class SampleSuggestion(SuggestionBase):
    sample_ref: str
    cells: list[CellSuggestion]


class BatchOutcome(BaseModel):
    sample_ref: str
    suggestion: SampleSuggestion | None = None
    error: str = ""  # shown next to the sample so the job can be retried
