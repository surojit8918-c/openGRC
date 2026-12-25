# AI module: architecture and contracts

## Request path (data flow, level 2)

```
Django view -> feature.run(actor, input)
  P7.1 check role           ai/common/permissions.py   (admin, project manager, auditor)
  P7.2 build input          labels from the project type; untrusted text inside delimiters
  P7.3 call model           AIClient.generate(): limiter -> cache -> Groq -> validate -> retry once
  P7.4 verify               quotes, numbers, references, duplicates (all plain code)
  return Suggestion         plain text, with warnings and a run_id
Django view shows Accept / Edit / Discard
  P7.5 person decides       app saves via its own forms, then client.record_disposition(run_id, ...)
```

The model is never trusted with permissions, counts, ratings, references or state. Code does those.

## Using it from Django

```python
from ai.client.client import AIClient
from ai.common.permissions import Actor
from ai.common.settings import AISettings
from ai.risk_control_drafter import RiskControlDrafter, ObjectiveInput

client = AIClient(AISettings.from_env(), runlog=DjangoRunLog())   # build once, e.g. in AppConfig.ready
suggestion = RiskControlDrafter(client).run(Actor(str(request.user.id), project_role), ObjectiveInput(...))
```

* `project_role` is the user's effective role on the record's project (`admin`, `project_manager`,
  `auditor`, `viewer`, `business_user`). Anything else raises `AIPermissionDenied`.
* Catch `AIError` and show `exc.user_message` ("AI is unavailable, try again", "AI is not set up").
  Leave the screen usable.
* `DjangoRunLog` implements `record(run)` and `set_disposition(run_id, disposition, user_id)` against
  the AI run model. Until then the default `JsonlRunLog` writes `runtime/ai_runs.jsonl`.
* Render every AI string with Django's default escaping. Never use `|safe`.
* "Check all samples": call `EvidenceChecker.check_many(...)` from a django-q2 task; the limiter
  paces under the token cap and `on_progress` feeds the progress bar.
* Similar issues: `IssueIndex` has the same signature the Postgres version needs. Swap its storage
  for a pgvector column (384 dimensions) and `ORDER BY embedding <=> query`, keeping the
  organization and visible-project filters.

## Features

| Feature | Input model | Reply schema | Code checks after the model |
| --- | --- | --- | --- |
| Risk and control drafter | `ObjectiveInput` | `RiskControlDraft` | every risk covered, unique keys, rating computed, repeats of existing items dropped (existing controls become links) |
| Test step drafter | `ControlInput` | `TestStepDraft` | no judgement verbs or vague words, 200 characters, no repeats |
| Evidence checker | `SampleInput` | `EvidenceCheck` | 5,000-token cap, quote found word for word else "Can't tell" (marked unsupported), one result per attribute |
| Issue writer | `FailedTestInput` | `IssueDraft` | "X of Y" matches the test, condition states the count, no invented numbers, severity in the project type's list, cause set to "To be confirmed with <owner>" when none is known |
| Action checker | `SubmissionInput` | `ActionCheck` | quotes verified, "Fixes it" without a verified quote becomes "Partly fixes it" |
| Report summary writer | `ProjectSnapshot` | `ReportSummary` | 150 to 300 words, every number in the data, every reference exists and is listed |
| Similar past issues | `IssueIndex.search(...)` | none (local) | organization and visible-project filter, top 5 with cosine score |

## Reading a run in the log

Each AI run records feature, record type and id, model, prompt version, tokens, time, result
(ok, failed, rate_limited), the raw output, the user, and the disposition (pending, accepted,
edited, discarded).

## Open questions found while building (for the team)

1. **Missing evidence cannot carry a quote.** The rule "no verified quote means Can't tell" turns a
   planted "approval missing" exception into Can't tell, not Exception. Decide whether the answer key
   for those samples says Can't tell (current starter set), or allow an Exception with no quote when
   the checker says which expected document is absent. The 90% pass mark depends on this.
2. **Duplicate-similarity threshold** for the dedupe check: 0.8 is a starting value, to tune on the 20-objective set.
3. **Judge model and rubric**: `AI_JUDGE_MODEL` defaults to the 120b model; rubrics are in `ai/evals/rubrics/`.
4. **Action checker re-run on resubmission**: not yet wired; each submission is one `run()` call, so re-running is just another call.
5. **Groq limits**: confirm the real numbers in the Groq console and set the `AI_*_PER_*` values in `.env`.
6. **Real embeddings**: install `requirements-embeddings.txt` to measure the 80% top-3 pass mark. The offline hashing embedder is for plumbing only.
