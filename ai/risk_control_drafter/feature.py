"""Risk and control drafter: "Draft with AI" on an objective."""

from __future__ import annotations

from ai.common.domain import risk_rating, risk_score
from ai.common.feature import Feature
from ai.common.format import bullets, untrusted
from ai.common.permissions import Actor
from ai.risk_control_drafter.models import (
    DraftControl,
    DroppedItem,
    ObjectiveInput,
    RiskControlDraft,
    RiskControlSuggestion,
    SuggestedMitigation,
    SuggestedRisk,
)
from ai.safety.claims import NumberCheck
from ai.safety.injection import clean_fields
from ai.safety.similarity import is_duplicate
from ai.safety.text import plain


def _number_check(data: ObjectiveInput) -> NumberCheck:
    return NumberCheck(
        data.objective_title, data.process_description,
        *[i.title for i in data.existing_risks + data.existing_controls],
    )  # fmt: skip


def _bad_numbers(check: NumberCheck, item) -> list[str]:
    own = {str(getattr(item, a)) for a in ("impact", "likelihood") if hasattr(item, a)}
    return check.bad(item.title, item.description, getattr(item, "reason", ""), extra=own)


def _invented(draft: RiskControlDraft, data: ObjectiveInput) -> str | None:
    check = _number_check(data)
    bad = [
        f"'{i.title}' {n}" for i in draft.risks + draft.controls if (n := _bad_numbers(check, i))
    ]
    return f"these items use numbers that are not in the input: {bad[:3]}" if bad else None


class RiskControlDrafter(Feature):
    name = "risk_control_drafter"
    prompt_name = "risk_control_drafter"
    schema = RiskControlDraft
    max_output_tokens = 3500

    def run(self, actor: Actor, data: ObjectiveInput) -> RiskControlSuggestion:
        self.authorize(actor)
        data = data.model_copy(deep=True)
        removed = clean_fields(
            [
                (data, "process_description", "process description"),
                (data, "objective_title", "title"),
            ]
        )
        variables = {
            **data.labels.prompt_vars(),
            "objective_block": untrusted(
                "OBJECTIVE",
                f"Title: {data.objective_title}\nProcess description:\n{data.process_description}",
            ),
            "existing_risks": untrusted(
                "EXISTING RISKS", bullets(f"{i.ref} {i.title}" for i in data.existing_risks)
            ),
            "existing_controls": untrusted(
                "EXISTING CONTROLS", bullets(f"{i.ref} {i.title}" for i in data.existing_controls)
            ),
        }
        result = self.call_model(
            actor, variables, record_type="objective", record_id=data.objective_id,
            retry_once_if=lambda draft: _invented(draft, data),
        )  # fmt: skip
        out = self._postprocess(result.value, data, self.run_info(result))
        out.warnings = removed + out.warnings
        return out

    # Deterministic checks the model must not be trusted with: duplicates, ratings.
    def _postprocess(self, draft: RiskControlDraft, data: ObjectiveInput, info: dict):
        dropped: list[DroppedItem] = []
        warnings: list[str] = []

        # risks: drop invented numbers, repeats of existing risks, and repeats inside the draft
        check = _number_check(data)
        kept_risks, dropped_risk_keys = [], set()
        for risk in draft.risks:
            if _bad_numbers(check, risk):
                reason = "Uses a number that is not in the input"
            elif any(is_duplicate(risk.title, e.title) for e in data.existing_risks):
                reason = "Repeats an existing item"
            elif any(is_duplicate(risk.title, k.title) for k in kept_risks):
                reason = "Repeats another suggestion"
            else:
                kept_risks.append(risk)
                continue
            dropped.append(DroppedItem(kind="risk", title=risk.title, reason=reason))
            dropped_risk_keys.add(risk.key)

        # controls: a repeat of an existing control becomes a link to that control
        kept_controls: list[DraftControl] = []
        control_to_existing: dict[str, str] = {}
        control_alias: dict[str, str] = {}
        for ctl in draft.controls:
            existing = next(
                (e for e in data.existing_controls if is_duplicate(ctl.title, e.title)), None
            )
            first = next((k for k in kept_controls if is_duplicate(ctl.title, k.title)), None)
            if not existing and _bad_numbers(check, ctl):
                control_to_existing.pop(ctl.key, None)
                control_alias[ctl.key] = ""  # its links go with it
                dropped.append(DroppedItem(kind="control", title=ctl.title,
                                           reason="Uses a number that is not in the input"))  # fmt: skip
            elif existing:
                control_to_existing[ctl.key] = existing.ref
                dropped.append(DroppedItem(kind="control", title=ctl.title,
                                           reason=f"Repeats existing {existing.ref}; linked instead"))  # fmt: skip
            elif first:
                control_alias[ctl.key] = first.key
                dropped.append(DroppedItem(kind="control", title=ctl.title,
                                           reason="Repeats another suggestion"))  # fmt: skip
            else:
                kept_controls.append(ctl)

        mitigations, seen = [], set()
        for m in draft.mitigations:
            if m.risk_key in dropped_risk_keys:
                continue
            ckey = control_alias.get(m.control_key, m.control_key)
            if not ckey:
                continue
            pair = (m.risk_key, ckey, control_to_existing.get(ckey, ""))
            if pair in seen:
                continue
            seen.add(pair)
            if ckey in control_to_existing:
                mitigations.append(SuggestedMitigation(risk_key=m.risk_key,
                                                       existing_control_ref=control_to_existing[ckey]))  # fmt: skip
            else:
                mitigations.append(SuggestedMitigation(risk_key=m.risk_key, control_key=ckey))

        covered = {m.risk_key for m in mitigations}
        for risk in kept_risks:
            if risk.key not in covered:
                warnings.append(f"{risk.key} '{risk.title}' has no control; it would show as not covered")  # fmt: skip
        covering = {m.control_key for m in mitigations if m.control_key}
        for ctl in kept_controls:
            if ctl.key not in covering:
                warnings.append(f"{ctl.key} '{ctl.title}' covers no risk")

        suggested_risks = [
            SuggestedRisk(
                **r.model_dump(),
                score=risk_score(r.impact, r.likelihood),
                rating=risk_rating(risk_score(r.impact, r.likelihood)),
            )  # fmt: skip
            for r in kept_risks
        ]
        payload = plain(
            {
                "risks": [r.model_dump() for r in suggested_risks],
                "controls": [c.model_dump() for c in kept_controls],
                "mitigations": [m.model_dump() for m in mitigations],
                "dropped": [d.model_dump() for d in dropped],
            }
        )
        return RiskControlSuggestion(**payload, warnings=warnings, **info)
