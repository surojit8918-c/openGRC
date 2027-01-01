"""Token use per feature from the AI run log.   python tools/usage.py"""

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

LOG = Path(__file__).resolve().parents[1] / "runtime" / "ai_runs.jsonl"

totals = defaultdict(lambda: [0, 0, 0])
reasons = Counter()
for line in LOG.read_text(encoding="utf-8").splitlines():
    try:
        run = json.loads(line)
    except ValueError:
        continue
    if run.get("event") == "run" and not run.get("cached"):
        row = totals[run["feature"]]
        row[0] += 1
        row[1] += run.get("attempts", 1) > 1
        row[2] += run["input_tokens"] + run["output_tokens"]
        if run.get("retry_reason"):
            # drop the quoted details so that like causes are counted together
            reasons[(run["feature"], re.sub(r"\d+", "N", run["retry_reason"].split(":")[0].split("[")[0]).split(".")[0].strip())] += 1

for name, (calls, retried, tokens) in sorted(totals.items()):
    print(
        f"{name:24} calls {calls:3}  retried {retried:3}  avg {tokens // calls:6}  total {tokens:8}"
    )

if reasons:
    print("\nWhy first replies were rejected:")
    for (name, why), count in reasons.most_common(12):
        print(f"  {count:3}  {name}: {why}")
