"""Report summary writer: "Draft summary" on the report screen."""

from __future__ import annotations

from collections import Counter

from ai.common.errors import ReplyRejected
from ai.common.feature import Feature
from ai.common.format import bullets, untrusted
from ai.common.permissions import Actor
from ai.report_summary.checks import uncited_numbers, wrong_counts
from ai.report_summary.models import (
    ProjectSnapshot,
    ReportSummary,
    ReportSummarySuggestion,
)
from ai.safety.injection import clean_fields
from ai.safety.numbers import allowed_from, refs_in, unsupported_numbers
from ai.safety.text import plain

MIN_WORDS, MAX_WORDS = 150, 300


def facts(data: ProjectSnapshot) -> dict[str, int]:
    by_sev = Counter(i.severity for i in data.issues)
    status = Counter(i.status for i in data.issues)
    out = {
        "controls tested": data.tests_total,
        "controls effective": data.tests_effective,
        "controls ineffective": data.tests_ineffective,
        "samples tested": data.samples_tested,
        "sample exceptions": data.sample_exceptions,
        "issues raised": len(data.issues),
        "overdue actions": len(data.overdue_actions),
    }
    for sev in data.severities:
        out[f"{sev} issues"] = by_sev.get(sev, 0)
    for st in ("Draft", "Open", "Closed"):
        out[f"{st} issues"] = status.get(st, 0)
    return out


def allowed_numbers(data: ProjectSnapshot) -> set[str]:
    nums = {str(v) for v in facts(data).values()}
    nums |= allowed_from(
        data.scope, data.project_name,
        *[i.condition + " " + i.title for i in data.issues],
        *[a.title + " " + a.due_date for a in data.overdue_actions],
    )  # fmt: skip
    return nums


def make_validator(data: ProjectSnapshot):
    issue_refs = {i.ref for i in data.issues}
    action_refs = {a.ref for a in data.overdue_actions}
    allowed = allowed_numbers(data)
    known_facts = facts(data)
    issue_numbers = {i.ref: allowed_from(f"{i.title} {i.condition}") for i in data.issues}
    general = {str(v) for v in known_facts.values()} | allowed_from(data.scope, data.project_name)

    def check(reply: ReportSummary) -> None:
        full = " ".join(s.text for s in reply.sentences)
        words = len(full.split())
        if not MIN_WORDS <= words <= MAX_WORDS:
            fix = (
                "Lengthen it to about 200 words by adding 3 sentences on the risk each finding "
                "creates and what management should do next"
                if words < MIN_WORDS
                else "Shorten it to about 220 words by merging or removing repeated points"
            )
            raise ReplyRejected(
                f"the summary has {words} words; it must have {MIN_WORDS} to {MAX_WORDS}. {fix}"
            )
        for s in reply.sentences:
            # real action references sometimes get listed here; they are valid, just not issues
            s.issue_refs = [r for r in s.issue_refs if r not in action_refs]
            # a known issue named in the sentence is what it rests on: list it rather than reject
            named = sorted(r for r in refs_in(s.text) if r in issue_refs and r not in s.issue_refs)
            s.issue_refs = s.issue_refs + named
            listed = set(s.issue_refs)
            if not listed <= issue_refs:
                raise ReplyRejected(f"unknown issue reference(s): {sorted(listed - issue_refs)}")
            mentioned = refs_in(s.text)
            unknown = {r for r in mentioned if r not in issue_refs | action_refs}
            if unknown:
                raise ReplyRejected(
                    f"the text names references that do not exist: {sorted(unknown)}"
                )
        wrong = wrong_counts(full + " " + reply.rating_reason, known_facts)
        if wrong:
            raise ReplyRejected(f"wrong counts: {wrong[:3]}")
        for s in reply.sentences:
            uncited = uncited_numbers(s.text, set(s.issue_refs), issue_numbers, general)
            if uncited:
                raise ReplyRejected(
                    f"this sentence uses {uncited} from an issue it does not list in issue_refs: '{s.text}'"
                )
        bad = unsupported_numbers(full + " " + reply.rating_reason, allowed)
        if bad:
            raise ReplyRejected(f"numbers not found in the data: {bad}")

    return check


class ReportSummaryWriter(Feature):
    name = "report_summary"
    prompt_name = "report_summary"
    schema = ReportSummary
    max_output_tokens = 1800

    def run(self, actor: Actor, data: ProjectSnapshot) -> ReportSummarySuggestion:
        self.authorize(actor)
        data = data.model_copy(deep=True)
        removed = clean_fields(
            [(data, "scope", "scope")]
            + [(i, "condition", f"condition of {i.ref}") for i in data.issues]
        )
        issues = bullets(
            f"{i.ref} | {i.severity} | {i.status} | {i.title} | {i.condition}" for i in data.issues
        )
        overdue = bullets(
            f"{a.ref} | issue {a.issue_ref or 'n/a'} | owner {a.owner} | due {a.due_date} | {a.title}"
            for a in data.overdue_actions
        )
        variables = {
            **data.labels.prompt_vars(),
            "project_name": untrusted("PROJECT NAME", data.project_name),
            "scope_block": untrusted("SCOPE", data.scope),
            "facts_block": bullets(f"{k}: {v}" for k, v in facts(data).items()),
            "issues_block": untrusted("ISSUES", issues),
            "overdue_block": untrusted("OVERDUE ACTIONS", overdue),
        }
        result = self.call_model(
            actor, variables, record_type="project", record_id=data.project_id,
            validator=make_validator(data),
        )  # fmt: skip
        reply = result.value
        clean = plain(reply.model_dump())
        text = " ".join(s["text"] for s in clean["sentences"])
        return ReportSummarySuggestion(
            warnings=removed,
            summary=text,
            sentences=clean["sentences"],
            word_count=len(text.split()),
            overall_rating=clean["overall_rating"],
            rating_reason=clean["rating_reason"],
            **self.run_info(result),
        )
