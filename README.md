# openGRC: AI module

The AI part of openGRC, built and tested on its own (no Django, no database needed yet).
Six features call Groq; "Similar past issues" runs a local embedding model. AI only drafts:
every output is a suggestion that a person accepts, edits or discards.

## Run it in VS Code (about 5 minutes)

1. Open this folder in VS Code. Install the recommended extensions (Python, Ruff).
2. Create a virtual environment and install:
   ```
   python3.12 -m venv .venv
   source .venv/bin/activate          # Windows: .venv\Scripts\activate
   pip install -r requirements-dev.txt
   ```
   Then pick `.venv` as the interpreter (Ctrl/Cmd+Shift+P, "Python: Select Interpreter").
3. Run the tests (no Groq, no key needed): open the Testing panel, or run `pytest`.
4. Offline check of everything: `python -m ai eval all --fake`
5. Live Groq: copy `.env.example` to `.env`, paste your free key from console.groq.com, then
   `python -m ai status` and `python -m ai eval risk_control_drafter`.

The **Run and Debug** panel has ready-made launch configurations (status, offline evals, a live
eval, and a live run on a sample input).

## Commands

| Command | What it does |
| --- | --- |
| `python -m ai status` | Shows settings, models, limits and prompt versions |
| `python -m ai run <feature> --input samples/<feature>.json` | Runs one feature on a JSON input and prints the suggestion |
| `python -m ai eval <feature or all> [--fake] [--no-judge] [--limit N]` | Runs a test set and prints the score against the pass marks |
| `python -m ai eval all --write-scores` | Live only. Updates `ai/SCORES.md` |
| `python tools/build_starter_testsets.py` | Rewrites the starter test sets, keys and saved replies |
| `pytest` / `ruff check .` | Tests and lint |

`--fake` replays saved replies, so it proves the plumbing and scorers, not model quality.
Full live runs use real tokens: the free tier is about 200,000 a day, so run full sets at most once a day.
Replies are cached on disk (`AI_CACHE_ENABLED=true`), so unchanged cases are not sent again.

## Folder structure

```
ai/
  common/            settings, errors, roles, domain rules, token estimate, Feature base class
  client/            the ONE Groq client: limiter, cache, run log, strict schema, fake transport
  prompts/           one versioned .md file per prompt
  safety/            delimiters, injection scan, quote check, number check, plain text, duplicates
  risk_control_drafter/  test_step_drafter/  evidence_checker/  issue_writer/
  action_checker/    report_summary/        one folder per Groq feature: models.py + feature.py
  similar_issues/    local embeddings + vector index (no Groq)
  evals/             test-set runner, scorers, judge, rubrics, pass marks, SCORES writer
  registry.py  cli.py  SCORES.md
testsets/            inputs only (plus saved_replies/ for offline runs)
answer_key/          expected answers: read only by ai/evals
samples/             one input per feature for `python -m ai run`
tests/               pytest suite (never calls Groq)
tools/               starter test-set builder
docs/                architecture and test-set format
```

## How the rules in the requirements are met

| Rule | Where |
| --- | --- |
| 1 One client, 30 s timeout, 429 wait and retry twice, "AI is unavailable" | `ai/client/client.py` |
| 2 Strict JSON schema out, validated again, one retry | `ai/client/schema.py`, `client.py` |
| 3 Suggestions, not saves | features return suggestion models; app calls `client.record_disposition()` |
| 4 Quotes checked word for word | `ai/safety/quotes.py`, evidence and action checkers |
| 5 Numbers checked by code | `ai/safety/numbers.py`, issue writer and report summary |
| 6 Evidence is data | `ai/safety/delimiters.py`, prompt notice, `injection.py`, `text.py` |
| 7 Prompts in versioned files, with labels | `ai/prompts/*.md` |
| 8 Test sets, key kept apart, one command | `ai/evals/`, `python -m ai eval` |
| 9 No Groq in automated tests | `FakeTransport`; tests use it only |
| 10 Every call logged as an AI run | `ai/client/runlog.py` |

See `docs/ai_module.md` for the contracts and how to plug this into the Django app.
