"""One command runs a feature's test set and prints its score.

python -m ai eval risk_control_drafter          # live, uses Groq (needs GROQ_API_KEY)
python -m ai eval all --fake                    # offline plumbing check, saved replies
"""

from __future__ import annotations

import time
from dataclasses import dataclass, replace
from datetime import date

from ai.client.client import AIClient
from ai.client.fake import FakeTransport
from ai.client.limiter import RateLimiter
from ai.client.runlog import JsonlRunLog, MemoryRunLog, TeeRunLog
from ai.common.permissions import Actor
from ai.common.settings import AISettings
from ai.evals.judge import Judge
from ai.evals.keys import FULL_DATA, SAVED_REPLIES
from ai.evals.passmarks import FEATURES, REQUIRED_CASES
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
    duration_s: float = 0.0
    waited_s: float = 0.0  # part of duration_s spent waiting for Groq rate limits
    cached_calls: int = 0


def format_duration(seconds: float) -> str:
    if seconds < 60:
        return f"{seconds:.1f}s"
    minutes, secs = divmod(round(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes:02d}m {secs:02d}s" if hours else f"{minutes}m {secs:02d}s"


def build_client(
    settings: AISettings, fake: bool, dataset: str = ""
) -> tuple[AIClient, MemoryRunLog]:
    runlog = MemoryRunLog()
    if fake:
        client = AIClient(
            replace(settings, enabled=True, cache_enabled=False),
            transport=FakeTransport(
                saved_dir=FULL_DATA / "saved_replies" if dataset == "full" else SAVED_REPLIES
            ),
            runlog=runlog,
            limiter=RateLimiter(10**6, 10**9, sleep=lambda _s: None),
        )
    else:
        runlog = TeeRunLog(JsonlRunLog(settings.runlog_path))  # rule 10: every call is kept
        client = AIClient(settings, runlog=runlog)
    return client, runlog


def run_eval(feature: str, settings: AISettings, *, fake: bool, use_judge: bool = True,
             limit: int | None = None, dataset: str = "", log=print) -> EvalRun:  # fmt: skip
    client, runlog = build_client(settings, fake, dataset)
    verdicts = None if fake else settings.runlog_path.with_name("judge_verdicts.jsonl")
    judge = Judge(client, record_to=verdicts) if use_judge else None
    real = feature == "similar_issues" and not fake
    embedder = get_embedder(settings.embedding_model) if real else HashingEmbedder()
    started = time.perf_counter()

    def timed_log(message: str) -> None:
        log(f"{message}  [+{format_duration(time.perf_counter() - started)}]")

    ctx = EvalContext(client=client, judge=judge, actor=EVAL_ACTOR, limit=limit,
                      embedder=embedder, log=timed_log, dataset=dataset)  # fmt: skip

    def show_wait(seconds: float, why: str) -> None:
        log(f"    waiting {seconds:.0f}s: {why}")

    client.on_wait = client.limiter.on_wait = show_wait
    log(f"{feature}:")
    result = SCORERS[feature](ctx)
    duration = time.perf_counter() - started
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
        duration_s=duration,
        waited_s=client.limiter.waited_s + client.retry_waited_s,
        cached_calls=len([r for r in runs if r.cached]),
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
    required = REQUIRED_CASES.get(r.feature.removesuffix("_full").removesuffix("_hard"), 0)
    if r.passed and r.n_cases < required:
        verdict = f"PASSED as a smoke test only ({r.n_cases} of {required} cases, so not done)"
    lines.append(f"  -> {r.feature}: {verdict} on {r.n_cases} cases; "
                 f"{run.calls} calls, ~{run.tokens_used:,} tokens ({run.mode})")  # fmt: skip
    if run.mode == "live" and run.tokens_used > daily_tokens * 0.4:
        lines.append(
            f"  ! used more than 40% of the {daily_tokens:,}-token daily allowance: run full sets once a day"
        )
    per_case = run.duration_s / r.n_cases if r.n_cases else 0.0
    timing = (f"  time: {format_duration(run.duration_s)} total, {format_duration(per_case)} per case, "
              f"{format_duration(run.waited_s)} of it waiting for rate limits")  # fmt: skip
    if run.cached_calls:
        timing += f" ({run.cached_calls} replies from cache, so faster than a fresh run)"
    lines.append(timing)
    for note in r.notes:
        lines.append(f"  note: {note}")
    # errors (a call or reply that failed) come first, so they are never cut off
    ordered = sorted(r.failures, key=lambda f: "drafted" in f or "key risk" in f)
    for f in ordered[:12]:
        lines.append(f"  - {f}")
    if len(ordered) > 12:
        lines.append(f"  ... {len(ordered) - 12} more lines in runtime/eval_{r.feature}.txt")
    return "\n".join(lines)
