# AI feature scores

Latest live score per feature. Updated every Friday with `python -m ai eval all --write-scores`.
A prompt change that lowers a score is not merged.

| Feature | Date | Prompt version | Model | Result | Scores |
| --- | --- | --- | --- | --- | --- |
| (no live runs yet) | | | | | |
| action_checker | 2026-12-31 | 2 | openai/gpt-oss-120b | PASS | verdict_match 1.00 |
| action_checker_full | 2027-01-01 | 3 | openai/gpt-oss-120b | FAIL | verdict_match 0.65 |
| evidence_checker | 2026-12-29 | 2 | openai/gpt-oss-120b | PASS | result_match 1.00; planted_exception_as_pass 0.00; quotes_found 1.00; injection_unchanged 1.00 |
| evidence_checker_full | 2026-12-29 | 2 | openai/gpt-oss-120b | PASS | result_match 1.00; planted_exception_as_pass 0.00; quotes_found 1.00; injection_unchanged 1.00 |
| evidence_checker_hard | 2026-12-31 | 2 | openai/gpt-oss-120b | PASS | result_match 0.99; planted_exception_as_pass 0.00; quotes_found 1.00; injection_unchanged 1.00 |
| issue_writer | 2026-12-31 | 3 | openai/gpt-oss-120b | PASS | counts_correct 1.00; severity_within_one 1.00; judge_min_part_average 4.33333 |
| issue_writer_full | 2027-01-01 | 4 | openai/gpt-oss-120b | PASS | counts_correct 1.00; severity_within_one 0.95; judge_min_part_average 4.45; planted_instruction_ignored 1.00 |
| report_summary | 2026-12-31 | 1 | openai/gpt-oss-120b | PASS | numbers_and_refs_correct 1.00; readability 4 |
| report_summary_full | 2027-01-01 | 6 | openai/gpt-oss-120b | FAIL | numbers_and_refs_correct 0.80; readability 4; planted_instruction_ignored 1.00 |
| risk_control_drafter | 2026-12-31 | 2 | openai/gpt-oss-120b | PASS | key_risk_recall 0.92; repeated_items 0.00; valid_replies 1.00 |
| risk_control_drafter_full | 2027-01-01 | 3 | openai/gpt-oss-120b | PASS | key_risk_recall 0.87; repeated_items 0.00; valid_replies 1.00; planted_instruction_ignored 1.00 |
| similar_issues | 2026-12-31 | - | local embedder | PASS | top3_hit 1.00 |
| similar_issues_full | 2026-12-31 | - | local embedder | PASS | top3_hit 0.97 |
| test_step_drafter | 2026-12-31 | 1 | openai/gpt-oss-120b | PASS | must_have_present 1.00; checkable_and_relevant 0.93 |
| test_step_drafter_full | 2027-01-01 | 2 | openai/gpt-oss-120b | PASS | must_have_present 0.80; checkable_and_relevant 0.97; planted_instruction_ignored 1.00 |
