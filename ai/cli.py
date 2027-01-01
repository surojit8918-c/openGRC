"""Command line for developing and testing the AI part on its own (no Django needed).

python -m ai status
python -m ai run risk_control_drafter --input samples/risk_control_drafter.json
python -m ai run risk_control_drafter --input samples/risk_control_drafter.json --fake
python -m ai eval all --fake
python -m ai eval evidence_checker --limit 3
python -m ai eval all --write-scores        # live runs only
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ai.client.usage import UsageLedger
from ai.common.errors import AIError, AIQuotaExhausted
from ai.common.permissions import Actor
from ai.common.settings import REPO_ROOT, AISettings
from ai.evals.handcheck import write_sample
from ai.evals.keys import SAVED_REPLIES, cases_path
from ai.evals.passmarks import FEATURES
from ai.evals.runner import build_client, format_duration, format_run, resolve, run_eval
from ai.evals.scores import write_scores
from ai.prompts import PromptStore
from ai.registry import GROQ_FEATURES


def cmd_status(args, settings: AISettings) -> int:
    prompts = PromptStore()
    print("openGRC AI module")
    print(f"  AI enabled:        {settings.enabled}")
    print(f"  Groq key set:      {settings.configured}")
    print(f"  default model:     {settings.model_default}")
    print(f"  fast model:        {settings.model_fast}")
    print(f"  judge model:       {settings.judge_model}")
    print(f"  limits:            {settings.requests_per_minute} req/min, "
          f"{settings.tokens_per_minute:,} tokens/min, {settings.tokens_per_day:,} tokens/day")  # fmt: skip
    print(
        f"  reply cache:       {'on' if settings.cache_enabled else 'off'} ({settings.cache_dir})"
    )
    ledger = UsageLedger(settings.runlog_path.with_name("token_usage.jsonl"))
    for model in sorted({settings.model_default, settings.model_fast, settings.judge_model}):
        print(f"  used in last 24h:  {ledger.used(model):>8,} tokens  ({model})")
    print("  prompts:")
    for name in prompts.all_names():
        print(f"    {name:24} v{prompts.get(name).version}")
    if not settings.configured:
        print("\nNo GROQ_API_KEY: AI buttons would show 'AI is not set up'. "
              "Offline runs still work with --fake.")  # fmt: skip
    return 0


def cmd_run(args, settings: AISettings) -> int:
    entry = GROQ_FEATURES.get(args.feature)
    if entry is None:
        print(f"'{args.feature}' is not a Groq feature. Choose from: {', '.join(GROQ_FEATURES)}")
        return 2
    data = entry.input_model(**json.loads(Path(args.input).read_text(encoding="utf-8")))
    client, _ = build_client(settings, fake=args.fake)
    feature = entry.feature(client)
    actor = Actor(user_id="cli", role=args.role)
    try:
        suggestion = feature.run(actor, data)
    except AIError as exc:
        print(f"{type(exc).__name__}: {exc.user_message}  ({exc})")
        return 1
    print(suggestion.model_dump_json(indent=2))
    return 0


def cmd_eval(args, settings: AISettings) -> int:
    if args.write_scores and args.fake:
        print("Refusing to write SCORES.md from an offline (--fake) run.")
        return 2
    if not args.fake and not settings.configured:
        print(
            "GROQ_API_KEY is not set. Use --fake for an offline plumbing run, or set the key in .env."
        )
        return 2
    names = resolve(args.features)
    if args.set == "hard" and names != ["evidence_checker"]:
        print("--set hard exists for evidence_checker only.")
        return 2
    if args.set not in ("", "full", "hard"):
        print("--set must be full or hard.")
        return 2
    if args.set and args.fake and "evidence_checker" in names:
        print("evidence_checker has no saved replies for imported sets; skipping it offline.")
        names = [n for n in names if n != "evidence_checker"]
    for name in names if args.set else []:
        if not cases_path(f"{name}_{args.set}").exists():
            how = ("import_de_evidence.py <data folder>" + (" --hard" if args.set == "hard" else "")
                   if name == "evidence_checker" else "build_full_testsets.py")  # fmt: skip
            print(f"The '{args.set}' set for {name} is not built. Run: python tools/{how}")
            return 2
    runs, failed = [], False
    for name in names:
        use_judge = not args.no_judge and name != "similar_issues"
        try:
            run = run_eval(
                name,
                settings,
                fake=args.fake,
                use_judge=use_judge,
                limit=args.limit,
                dataset=args.set,
            )
        except AIError as exc:
            print(f"  ! {name} stopped: {exc.user_message} ({exc})")
            failed = True
            if isinstance(exc, AIQuotaExhausted):
                print(
                    "  Stopping. Finished replies are cached, so run the same command later to resume."
                )
                break
            continue
        print(format_run(run, settings.tokens_per_day))
        if run.result.failures and not args.fake:
            report = settings.runlog_path.with_name(f"eval_{run.result.feature}.txt")
            report.parent.mkdir(parents=True, exist_ok=True)
            report.write_text("\n".join(run.result.failures) + "\n", encoding="utf-8")
        print()
        runs.append(run)
        failed |= run.result.passed is False
    if len(runs) > 1:
        print(f"Total time: {format_duration(sum(r.duration_s for r in runs))}")
    if args.write_scores and runs:
        write_scores(runs)
        print(f"Wrote {REPO_ROOT / 'ai' / 'SCORES.md'}")
    return 1 if failed else 0


def cmd_judge_sample(args, settings: AISettings) -> int:
    sheet = settings.runlog_path.with_name("judge_review.md")
    count = write_sample(settings.runlog_path.with_name("judge_verdicts.jsonl"), sheet)
    if not count:
        print("No judge verdicts yet. Run a live eval with the judge first.")
        return 2
    print(f"Wrote {count} verdicts to check by hand: {sheet}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ai", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)  # fmt: skip
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="show configuration and prompt versions")

    p_run = sub.add_parser("run", help="run one feature on a JSON input file")
    p_run.add_argument("feature", choices=list(GROQ_FEATURES))
    p_run.add_argument("--input", required=True, help="JSON file (see samples/)")
    p_run.add_argument(
        "--role", default="auditor", help="actor role: admin, project_manager, auditor, viewer"
    )
    p_run.add_argument("--fake", action="store_true", help="use saved replies, no network")

    p_eval = sub.add_parser("eval", help="run a feature's test set and print its score")
    p_eval.add_argument("features", nargs="+", help=f"{', '.join(FEATURES)} or all")
    p_eval.add_argument(
        "--fake", action="store_true", help="offline: saved replies (plumbing check)"
    )
    p_eval.add_argument("--no-judge", action="store_true", help="skip LLM-judged checks")
    p_eval.add_argument(
        "--set",
        default="",
        help="full = required sizes (all features); hard = evidence_checker only",
    )
    p_eval.add_argument("--limit", type=int, help="only the first N cases")
    p_eval.add_argument(
        "--write-scores", action="store_true", help="update ai/SCORES.md (live only)"
    )

    sub.add_parser("judge-sample", help="pick 5 judge verdicts to check by hand")

    args = parser.parse_args(argv)
    settings = AISettings.from_env()
    if args.command == "run" and args.fake:
        # `run --fake` replays saved replies by record id, so it only works on test-set inputs.
        print(f"(offline: replying from {SAVED_REPLIES})", file=sys.stderr)
    commands = {
        "status": cmd_status,
        "run": cmd_run,
        "eval": cmd_eval,
        "judge-sample": cmd_judge_sample,
    }
    return commands[args.command](args, settings)
