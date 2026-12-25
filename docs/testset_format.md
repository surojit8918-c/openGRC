# Test-set format (contract with the Data workstream)

The real generator (`seed_demo`) must write the same files the starter builder writes.

```
testsets/<feature>/cases.json         [{"case_id": "...", "input": {...}}]   inputs only
answer_key/<feature>.json             {"<case_id>": {...}}                   expected answers
testsets/similar_issues/corpus.json   seeded prior-year issues (issue_id, organization_id, project_id, title, condition)
```

`input` is exactly the feature's input model (`ai/<feature>/models.py`). Evidence inputs carry
`files: [{"name", "text"}]` with text already extracted. Keys by feature:

| Feature | Key fields |
| --- | --- |
| risk_control_drafter | `key_risks: [{"any_of": [phrases]}]`, `existing: [titles]` |
| test_step_drafter | `must_have: [{"any_of": [phrases]}]` |
| evidence_checker | `verdicts: [Pass/Exception/Can't tell per attribute]`, `planted_exception`, `has_planted_instruction` |
| issue_writer | `exception_samples`, `sample_size`, `severity`, `reference` (model answer text for the judge) |
| action_checker | `verdict` |
| report_summary | `issue_refs`, `rating` |
| similar_issues | `expected_issue_id` |

Rules: a case file never contains answers; prompts never read `answer_key/` (a test enforces it);
the same seed gives the same files. `testsets/saved_replies/` is only for offline runs.
