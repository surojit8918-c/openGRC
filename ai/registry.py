"""One place that lists the features, so the CLI and the Django app can look them up by name."""

from __future__ import annotations

from dataclasses import dataclass

from ai.action_checker import ActionChecker, SubmissionInput
from ai.common.feature import Feature
from ai.evidence_checker import EvidenceChecker, SampleInput
from ai.issue_writer import FailedTestInput, IssueWriter
from ai.report_summary import ProjectSnapshot, ReportSummaryWriter
from ai.risk_control_drafter import ObjectiveInput, RiskControlDrafter
from ai.test_step_drafter import ControlInput, TestStepDrafter


@dataclass(frozen=True)
class Entry:
    feature: type[Feature]
    input_model: type


GROQ_FEATURES: dict[str, Entry] = {
    "risk_control_drafter": Entry(RiskControlDrafter, ObjectiveInput),
    "test_step_drafter": Entry(TestStepDrafter, ControlInput),
    "evidence_checker": Entry(EvidenceChecker, SampleInput),
    "issue_writer": Entry(IssueWriter, FailedTestInput),
    "action_checker": Entry(ActionChecker, SubmissionInput),
    "report_summary": Entry(ReportSummaryWriter, ProjectSnapshot),
}
