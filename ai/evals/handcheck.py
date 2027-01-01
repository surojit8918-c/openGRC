"""Rule 8: five of the judge's verdicts are checked by hand each week.

`python -m ai judge-sample` picks five recorded verdicts and writes a sheet to fill in.
"""

from __future__ import annotations

import json
import random
from pathlib import Path


def write_sample(verdicts: Path, sheet: Path, n: int = 5, seed: int | None = None) -> int:
    """Returns how many verdicts were written (the latest verdict per feature and case counts)."""
    if not verdicts.exists():
        return 0
    latest: dict[tuple[str, str], dict] = {}
    for line in verdicts.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
            latest[(row["feature"], row["case_id"])] = row
        except (ValueError, KeyError):
            continue
    picked = random.Random(seed).sample(list(latest.values()), min(n, len(latest)))
    parts = [
        "# Judge hand check",
        "",
        "For each verdict write Agree or Disagree, and why if you disagree.",
        "",
    ]
    for i, row in enumerate(picked, 1):
        parts += [f"## {i}. {row['feature']} / {row['case_id']}", "", "```", row["asked"], "```", "",
                  f"Judge: `{json.dumps(row['verdict'])}`", "", "Your check: ", ""]  # fmt: skip
    sheet.parent.mkdir(parents=True, exist_ok=True)
    sheet.write_text("\n".join(parts), encoding="utf-8")
    return len(picked)
