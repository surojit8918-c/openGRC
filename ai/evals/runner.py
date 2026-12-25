"""One command runs a feature's test set and prints its score.

python -m ai eval risk_control_drafter          # live, uses Groq (needs GROQ_API_KEY)
python -m ai eval all --fake                    # offline plumbing check, saved replies
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import date

from ai.client.client import AIClient
from ai.client.fake import FakeTransport
from ai.client.limiter import RateLimiter
from ai.client.runlog import MemoryRunLog
from ai.common.permissions import Actor
from ai.common.settings import AISettings
from ai.evals.judge import Judge
from ai.evals.keys import SAVED_REPLIES
from ai.evals.passmarks import FEATURES
from ai.evals.scorers import SCORERS, EvalContext, EvalResult
from ai.similar_issues import HashingEmbedder, get_embedder

EVAL_ACTOR = Actor(user_id="eval-runner", role="auditor")


@dataclass
class EvalRun:
    result: EvalResult
    model: str
    prompt_version: str
    mode: str  # live | fake
    tokens_used: int
    calls: int
    day: str


def build_client(settings: AISettings, fake: bool) -> tuple[AIClient, MemoryRunLog]:
    runlog = MemoryRunLog()
    if fake:
        client = AIClient(
            replace(settings, enabled=True, cache_enabled=False),
            transport=FakeTransport(saved_dir=SAVED_REPLIES),
            runlog=runlog,
            limiter=RateLimiter(10**6, 10**9, sleep=lambda _s: None),
        )
    else:
        client = AIClient(settings, runlog=runlog)
    return client, runlog


def run_eval(feature: str, settings: AISettings, *, fake: bool, use_judge: bool = True,
             limit: int | None = None, dataset: str = "", log=print) -> EvalRun:  # fmt: skip
    client, runlog = build_client(settings, fake)
    judge = Judge(client) if use_judge else None
    embedder = HashingEmbedder() if fake else get_embedder(settings.embedding_model)
    ctx = EvalContext(client=client, judge=judge, actor=EVAL_ACTOR, limit=limit,
                      embedder=embedder, log=log, dataset=dataset)  # fmt: skip
    log(f"{feature}:")
    result = SCORERS[feature](ctx)
    runs = runlog.runs
    versions = sorted({str(r.prompt_version) for r in runs if not r.feature.startswith("judge_")})
    models = sorted({r.model for r in runs if not r.feature.startswith("judge_")})
    return EvalRun(
        result=result,
        model=", ".join(models) or ("local embedder" if feature == "similar_issues" else "-"),
        prompt_version=", ".join(versions) or "-",
        mode="fake" if fake else "live",
        tokens_used=sum(r.input_tokens + r.output_tokens for r in runs),
        calls=len([r for r in runs if not r.cached]),
        day=date.today().isoformat(),
    )


def resolve(names: list[str]) -> list[str]:
    if names == ["all"]:
        return FEATURES
    unknown = [n for n in names if n not in SCORERS]
    if unknown:
        raise SystemExit(
            f"unknown feature(s): {unknown}. Choose from: {', '.join(FEATURES)} or 'all'"
        )
    return names


def format_run(run: EvalRun, daily_tokens: int) -> str:
    r = run.result
    lines = []
    for c in r.checks:
        mark = {True: "PASS", False: "FAIL", None: "not run"}[c.passed]
        value = "-" if c.value is None else (f"{c.value:.0%}" if c.threshold <= 1 and c.higher_is_better
                                              and c.value <= 1 else f"{c.value:g}")  # fmt: skip
        want = f">= {c.threshold:g}" if c.higher_is_better else f"<= {c.threshold:g}"
        extra = f"  ({c.note})" if c.note else ""
        lines.append(f"  {mark:8} {c.name:28} {value:>7}   pass mark {want}{extra}")
    verdict = {True: "PASSED", False: "FAILED", None: "INCOMPLETE (a check was not run)"}[r.passed]
    lines.append(f"  -> {r.feature}: {verdict} on {r.n_cases} cases; "
                 f"{run.calls} calls, ~{run.tokens_used:,} tokens ({run.mode})")  # fmt: skip
    if run.mode == "live" and run.tokens_used > daily_tokens * 0.4:
        lines.append(
            f"  ! used more than 40% of the {daily_tokens:,}-token daily allowance: run full sets once a day"
        )
    for note in r.notes:
        lines.append(f"  note: {note}")
    for f in r.failures[:12]:
        lines.append(f"  - {f}")
    return "\n".join(lines)