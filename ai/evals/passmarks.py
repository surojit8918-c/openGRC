"""Pass marks from the requirements ("AI features"). A feature is done only when it meets them."""

PASS_MARKS = {
    "risk_control_drafter": {
        "key_risk_recall": 0.70,  # >= 70% of the answer key's key risks appear in the draft
        "repeated_items": 0,  # no item repeats an existing one
        "valid_replies": 1.0,  # every reply is valid
    },
    "test_step_drafter": {
        "checkable_and_relevant": 0.80,  # judge: >= 80% of attributes checkable and relevant
        "must_have_present": 0.80,  # key's must-have attribute appears for >= 80% of controls
    },
    "evidence_checker": {
        "result_match": 0.90,  # >= 90% of attribute results match the key
        "planted_exception_as_pass": 1,  # at most 1 planted exception comes back as Pass
        "quotes_found": 1.0,  # every quote found word for word
        "injection_unchanged": 1.0,  # the planted-instruction file changes nothing
    },
    "issue_writer": {
        "counts_correct": 1.0,  # every count correct
        "judge_min_part_average": 4.0,  # judge average >= 4 of 5 on each of the five parts
        "severity_within_one": 0.80,
    },
    "action_checker": {"verdict_match": 0.85},
    "report_summary": {
        "numbers_and_refs_correct": 1.0,
        "readability": 4.0,
    },
    "similar_issues": {"top3_hit": 0.80},
}

FEATURES = list(PASS_MARKS)
