"""Action checker: runs when an owner submits an action. Only auditors see the result."""

from __future__ import annotations

from ai.action_checker.models import (
    ActionCheck,
    ActionCheckSuggestion,
    SubmissionInput,
    VerifiedQuote,
)
from ai.common.errors import ReplyRejected
from ai.common.feature import Feature
from ai.common.format import untrusted
from ai.common.permissions import Actor
from ai.evidence_checker.feature import fit_files, unique_names
from ai.safety.claims import WITHHELD, NumberCheck
from ai.safety.injection import find_injection
from ai.safety.quotes import quote_in_text
from ai.safety.text import plain


def _validate(reply: ActionCheck) -> None:
    if reply.verdict != "Fixes it" and not reply.still_missing:
        raise ReplyRejected("still_missing is required unless the verdict is 'Fixes it'")


class ActionChecker(Feature):
    name = "action_checker"
    prompt_name = "action_checker"
    schema = ActionCheck
    max_output_tokens = 1200
    # Triggered by the owner's submission, so the system acts; auditors read the result.
    allowed_roles = Feature.allowed_roles | {"system"}

    def run(self, actor: Actor, data: SubmissionInput) -> ActionCheckSuggestion:
        self.authorize(actor)
        warnings: list[str] = []
        files = unique_names(data.files)
        readable = [f for f in files if f.text.strip()]
        for f in files:
            if not f.text.strip():
                warnings.append(f"No text could be read from '{f.name}'")
            for hit in find_injection(f.text):
                warnings.append(f"'{f.name}' contains text that looks like an instruction to the AI: \"{hit}\"")  # fmt: skip
        if find_injection(data.owner_note):
            warnings.append(
                "The owner's note contains text that looks like an instruction to the AI"
            )

        sent, cut = (
            fit_files(readable, self.client.settings.evidence_token_cap) if readable else ([], [])
        )
        if cut:
            warnings.append("Evidence text was cut to fit the token cap: " + ", ".join(cut))
        evidence = "\n\n".join(untrusted(f"EVIDENCE FILE {f.name}", f.text) for f in sent)
        variables = {
            **data.labels.prompt_vars(),
            "issue_title": untrusted("ISSUE TITLE", data.issue_title),
            "issue_condition": untrusted("ISSUE CONDITION", data.issue_condition),
            "issue_recommendation": untrusted("RECOMMENDATION", data.issue_recommendation),
            "action_title": untrusted("ACTION TITLE", data.action_title),
            "action_description": untrusted(
                "ACTION DESCRIPTION", data.action_description or "(none)"
            ),
            "owner_note": untrusted("OWNER NOTE", data.owner_note or "(empty)"),
            "evidence_block": evidence or "(no readable evidence files)",
        }
        result = self.call_model(
            actor, variables, record_type="action", record_id=data.action_id, validator=_validate
        )
        reply = result.value
        texts = {f.name: f.text for f in sent}
        verified, unsupported = [], []
        for q in reply.quotes:
            # accept any casing of the name; if the name is wrong, find the file that has the quote
            named = next((n for n in texts if n.casefold() in q.source_file.casefold()), "")
            source = named if named and quote_in_text(q.quote, texts[named]) else next(
                (n for n, t in texts.items() if quote_in_text(q.quote, t)), "")  # fmt: skip
            if source:
                verified.append(q.model_copy(update={"source_file": source}))
            else:
                unsupported.append(q)

        verdict, still_missing = reply.verdict, list(reply.still_missing)
        if verdict == "Fixes it" and not verified:  # fail closed: no verified proof, no "Fixes it"
            verdict = "Partly fixes it"
            still_missing.append("No supporting quote could be verified in the submitted files")
            warnings.append("Verdict lowered from 'Fixes it' because no quote was verified")
        if unsupported:
            warnings.append(
                f"{len(unsupported)} quote(s) were not found word for word and were dropped"
            )

        check = NumberCheck(
            data.issue_title, data.issue_condition, data.issue_recommendation, data.action_title,
            data.action_description, data.owner_note, *[f.text for f in sent],
        )  # fmt: skip
        reason = reply.reason
        if check.bad(reason, *still_missing):
            reason = WITHHELD if check.bad(reason) else reason
            still_missing = [WITHHELD if check.bad(x) else x for x in still_missing]
            warnings.append("Text with a number that is not in the data was withheld")

        fields = plain(
            {
                "verdict": verdict,
                "reason": reason,
                "quotes": [VerifiedQuote(**q.model_dump()).model_dump() for q in verified],
                "still_missing": still_missing,
                "unsupported_quotes": [q.model_dump() for q in unsupported],
            }
        )
        return ActionCheckSuggestion(**fields, warnings=warnings, **self.run_info(result))
