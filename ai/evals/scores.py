"""ai/SCORES.md: the latest live score of each feature, updated every Friday.

Only live runs may be written (offline runs prove plumbing, not model quality). Each feature
keeps one row: date, prompt version, model, result and its numbers.
"""

from __future__ import annotations

from pathlib import Path

from ai.common.settings import REPO_ROOT
from ai.evals.passmarks import REQUIRED_CASES
from ai.evals.runner import EvalRun

SCORES_PATH = REPO_ROOT / "ai" / "SCORES.md"
HEADER = [
    "# AI feature scores",
    "",
    "Latest live score per feature. Updated every Friday with `python -m ai eval all --write-scores`.",
    "A prompt change that lowers a score is not merged.",
    "",
    "| Feature | Date | Prompt version | Model | Result | Scores |",
    "| --- | --- | --- | --- | --- | --- |",
]


def _row(run: EvalRun) -> str:
    r = run.result
    result = {True: "PASS", False: "FAIL", None: "INCOMPLETE"}[r.passed]
    required = REQUIRED_CASES.get(r.feature.removesuffix("_full").removesuffix("_hard"), 0)
    if r.passed and r.n_cases < required:
        result = f"SMOKE PASS ({r.n_cases}/{required} cases)"
    numbers = "; ".join(
        f"{c.name} {'n/a' if c.value is None else format(c.value, '.2f' if c.value <= 1 else 'g')}"
        for c in r.checks
    )
    return (
        f"| {r.feature} | {run.day} | {run.prompt_version} | {run.model} | {result} | {numbers} |"
    )


def write_scores(runs: list[EvalRun], path: Path = SCORES_PATH) -> None:
    if any(r.mode != "live" for r in runs):
        raise ValueError("only live runs can be written to SCORES.md")
    rows: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("| ") and not line.startswith(("| Feature", "| ---")):
                rows[line.split("|")[1].strip()] = line
    for run in runs:
        rows[run.result.feature] = _row(run)
    body = [rows[k] for k in sorted(rows)]
    path.write_text("\n".join(HEADER + body) + "\n", encoding="utf-8")
