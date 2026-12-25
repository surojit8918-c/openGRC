"""Small helpers that turn records into prompt text."""

from __future__ import annotations

from collections.abc import Iterable

from ai.common.models import RiskBrief
from ai.safety.delimiters import wrap


def bullets(items: Iterable[str], empty: str = "(none)") -> str:
    lines = [f"- {i}" for i in items if i]
    return "\n".join(lines) if lines else empty


def numbered(items: Iterable[str]) -> str:
    return "\n".join(f"{n}. {text}" for n, text in enumerate(items, start=1)) or "(none)"


def risks_block(risks: list[RiskBrief]) -> str:
    if not risks:
        return "(none listed)"
    return "\n".join(f"- {r.title}: {r.description}".rstrip(": ") for r in risks)


def untrusted(label: str, text: str) -> str:
    return wrap(label, text)
