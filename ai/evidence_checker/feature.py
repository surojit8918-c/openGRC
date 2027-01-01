"""Evidence checker: "Check with AI" on one sample, "Check all samples" on a control test."""

from __future__ import annotations

from collections.abc import Callable

from ai.common.errors import AIError, ReplyRejected
from ai.common.feature import Feature
from ai.common.format import numbered, untrusted
from ai.common.permissions import Actor
from ai.common.tokens import estimate_tokens, truncate_to_tokens
from ai.evidence_checker.models import (
    BatchOutcome,
    CellSuggestion,
    EvidenceCheck,
    EvidenceFile,
    SampleInput,
    SampleSuggestion,
)
from ai.safety.claims import WITHHELD, NumberCheck
from ai.safety.delimiters import PREAMBLE
from ai.safety.injection import find_injection
from ai.safety.quotes import quote_in_text
from ai.safety.text import to_plain_text


def unique_names(files: list[EvidenceFile]) -> list[EvidenceFile]:
    """Give repeated file names a suffix (approval.eml, approval_2.eml) so none hides another."""
    taken = {f.name.casefold() for f in files}
    seen: set[str] = set()
    out = []
    for f in files:
        name = f.name
        if name.casefold() in seen:
            stem, dot, ext = f.name.rpartition(".")
            n = 2
            while True:
                name = f"{stem}_{n}.{ext}" if dot else f"{ext}_{n}"
                if name.casefold() not in taken:
                    break
                n += 1
            taken.add(name.casefold())
        seen.add(name.casefold())
        out.append(EvidenceFile(name=name, text=f.text))
    return out


def fit_files(files: list[EvidenceFile], cap_tokens: int):
    """Share a token budget across files (small files keep all their text).

    Returns (files_to_send, names_that_were_cut).
    """
    remaining = cap_tokens
    order = sorted(range(len(files)), key=lambda i: estimate_tokens(files[i].text))
    allowance: dict[int, int] = {}
    for pos, idx in enumerate(order):
        fair = remaining // (len(order) - pos)
        used = min(estimate_tokens(files[idx].text), fair)
        allowance[idx] = used
        remaining -= used
    out, cut = [], []
    for i, f in enumerate(files):
        text, was_cut = truncate_to_tokens(f.text, max(allowance[i], 1))
        if was_cut:
            cut.append(f.name)
        out.append(EvidenceFile(name=f.name, text=text))
    return out, cut


def missing_numbers(reply: EvidenceCheck, n_attributes: int) -> list[int]:
    given = {r.attribute_number for r in reply.results}
    return [n for n in range(1, n_attributes + 1) if n not in given]


def _validator(n_attributes: int):
    """Numbers that can never be right: the reply is rejected, and fails if the retry is too."""

    def check(reply: EvidenceCheck) -> None:
        numbers = [r.attribute_number for r in reply.results]
        invalid = sorted({n for n in numbers if not 1 <= n <= n_attributes})
        if invalid:
            raise ReplyRejected(
                f"invalid attribute_number {invalid}: it must be between 1 and {n_attributes}"
            )
        repeated = sorted({n for n in numbers if numbers.count(n) > 1})
        if repeated:
            raise ReplyRejected(
                f"attribute_number {repeated} appears more than once: give exactly one result per attribute"
            )

    return check


def _ask_again_if_missing(n_attributes: int):
    """A gap is worth one more try, but must not lose the results that were given."""

    def check(reply: EvidenceCheck) -> str | None:
        missing = missing_numbers(reply, n_attributes)
        if not missing:
            return None
        return f"there is no result for attribute_number {missing}: give exactly one result per attribute"

    return check


class EvidenceChecker(Feature):
    name = "evidence_checker"
    prompt_name = "evidence_checker"
    schema = EvidenceCheck
    max_output_tokens = 1500

    def run(self, actor: Actor, sample: SampleInput) -> SampleSuggestion:
        self.authorize(actor)
        warnings: list[str] = []
        files = unique_names(sample.files)
        readable = [f for f in files if f.text.strip()]
        for f in files:
            if not f.text.strip():
                warnings.append(f"No text could be read from '{f.name}' (images are not read)")
            for hit in find_injection(f.text):
                warnings.append(f"'{f.name}' contains text that looks like an instruction to the AI: \"{hit}\"")  # fmt: skip

        if not readable:  # nothing to check: do not spend a call
            cells = [
                CellSuggestion(
                    attribute_number=n,
                    attribute=a,
                    verdict="Can't tell",
                    reason="No readable evidence text was submitted",
                )  # fmt: skip
                for n, a in enumerate(sample.attributes, start=1)
            ]
            return SampleSuggestion(sample_ref=sample.sample_ref, cells=cells, warnings=warnings)

        control_line = ""
        if sample.control_title:
            control_line = f"{sample.labels.control}: " + untrusted(
                "CONTROL TITLE", sample.control_title
            )
        variables = {
            **sample.labels.prompt_vars(),
            "sample_ref": untrusted("SAMPLE REFERENCE", sample.sample_ref),
            "control_line": control_line,
            "attributes_block": untrusted("TEST ATTRIBUTES", numbered(sample.attributes)),
            "evidence_block": "",
        }
        # the cap covers the whole input, so the files get what the rest leaves over
        frame = self.prompts.get(self.prompt_name).render(untrusted_notice=PREAMBLE, **variables)
        overhead = estimate_tokens(frame.system + frame.user) + sum(
            estimate_tokens(untrusted(f"EVIDENCE FILE {f.name}", "")) + 1 for f in readable
        )
        room = max(self.client.settings.evidence_token_cap - overhead, 100)
        sent, cut = fit_files(readable, room)
        if cut:
            warnings.append(
                f"Evidence text was cut to fit {self.client.settings.evidence_token_cap:,} tokens: "
                + ", ".join(cut)
            )
        blocks = "\n\n".join(untrusted(f"EVIDENCE FILE {f.name}", f.text) for f in sent)
        variables["evidence_block"] = blocks
        result = self.call_model(
            actor, variables, record_type="sample", record_id=sample.sample_id or sample.sample_ref,
            validator=_validator(len(sample.attributes)),
            retry_once_if=_ask_again_if_missing(len(sample.attributes)),
        )  # fmt: skip
        cells = self._verify(result.value, sample, sent)
        check = NumberCheck(
            sample.sample_ref, *sample.attributes, *[f.text for f in sent],
            extra={str(n) for n in range(1, len(sample.attributes) + 1)},
        )  # fmt: skip
        for cell in cells:
            if not cell.unsupported and check.bad(cell.reason):
                cell.reason = WITHHELD
                warnings.append(
                    f"Attribute {cell.attribute_number}: the reason was withheld (number not in the evidence)"
                )
        missing = missing_numbers(result.value, len(sample.attributes))
        if missing:
            warnings.append(
                f"The AI gave no result for attribute(s) {', '.join(map(str, missing))}; "
                'marked "Can\'t tell"'
            )
        return SampleSuggestion(
            sample_ref=sample.sample_ref, cells=cells, warnings=warnings, **self.run_info(result)
        )

    @staticmethod
    def _verify(reply: EvidenceCheck, sample: SampleInput, sent: list[EvidenceFile]):
        """Rule 4: a verdict without a quote that is found word for word becomes Can't tell."""
        texts = {f.name: f.text for f in sent}
        by_number = {r.attribute_number: r for r in reply.results}
        cells = []
        for n, attribute in enumerate(sample.attributes, start=1):
            r = by_number.get(n)
            if r is None:
                cells.append(CellSuggestion(attribute_number=n, attribute=attribute, verdict="Can't tell",
                                            reason="The AI gave no result for this attribute"))  # fmt: skip
                continue
            if r.verdict == "Can't tell":
                cells.append(CellSuggestion(attribute_number=n, attribute=attribute, verdict="Can't tell",
                                            reason=to_plain_text(r.reason)))  # fmt: skip
                continue
            named = r.source_file if r.source_file in texts else ""
            source = named if named and quote_in_text(r.quote, texts[named]) else next(
                (k for k, v in texts.items() if quote_in_text(r.quote, v)), "")  # fmt: skip
            if source:  # the quote is real; if the AI named the wrong file, report the right one
                cells.append(CellSuggestion(attribute_number=n, attribute=attribute, verdict=r.verdict,
                                            quote=to_plain_text(r.quote), source_file=source,
                                            reason=to_plain_text(r.reason)))  # fmt: skip
            else:
                cells.append(CellSuggestion(attribute_number=n, attribute=attribute, verdict="Can't tell",
                                            reason="Unsupported: the quote was not found word for word in the file",
                                            unsupported=True))  # fmt: skip
        return cells

    def check_many(
        self,
        actor: Actor,
        samples: list[SampleInput],
        on_progress: Callable[[int, int, BatchOutcome], None] | None = None,
    ) -> list[BatchOutcome]:
        """ "Check all samples". Run this from the background worker, not a web request.

        The client's limiter paces calls under the per-minute token cap, so 25 samples take
        about 5 minutes on the free tier. A failed sample is reported and the job carries on,
        so the failure is visible and can be retried on its own.
        """
        self.authorize(actor)
        outcomes = []
        for i, sample in enumerate(samples, start=1):
            try:
                outcome = BatchOutcome(
                    sample_ref=sample.sample_ref, suggestion=self.run(actor, sample)
                )
            except AIError as exc:
                outcome = BatchOutcome(sample_ref=sample.sample_ref, error=exc.user_message)
            outcomes.append(outcome)
            if on_progress:
                on_progress(i, len(samples), outcome)
        return outcomes
