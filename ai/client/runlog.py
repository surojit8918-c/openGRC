"""AI run log: one record per AI call (see the AI run record in the data model).

In the Django app this becomes a model. Here it is an append-only JSONL file or an
in-memory list. `disposition` starts as "pending" and is later set to accepted, edited
or discarded by the person's decision.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

DISPOSITIONS = {"pending", "accepted", "edited", "discarded"}


@dataclass
class AIRun:
    run_id: str
    feature: str
    record_type: str
    record_id: str
    model: str
    prompt_version: int
    input_tokens: int
    output_tokens: int
    duration_ms: int
    result: str  # ok | failed | rate_limited
    raw_output: str
    user_id: str
    disposition: str = "pending"
    cached: bool = False
    error: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


class RunLog(Protocol):
    def record(self, run: AIRun) -> None: ...
    def set_disposition(self, run_id: str, disposition: str, user_id: str = "") -> None: ...


class MemoryRunLog:
    def __init__(self) -> None:
        self.runs: list[AIRun] = []

    def record(self, run: AIRun) -> None:
        self.runs.append(run)

    def set_disposition(self, run_id: str, disposition: str, user_id: str = "") -> None:
        if disposition not in DISPOSITIONS:
            raise ValueError(f"unknown disposition {disposition!r}")
        for run in self.runs:
            if run.run_id == run_id:
                run.disposition = disposition

    def get(self, run_id: str) -> AIRun | None:
        return next((r for r in self.runs if r.run_id == run_id), None)


class JsonlRunLog:
    def __init__(self, path: Path):
        self.path = Path(path)

    def _append(self, payload: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload) + "\n")

    def record(self, run: AIRun) -> None:
        self._append({"event": "run", **asdict(run)})

    def set_disposition(self, run_id: str, disposition: str, user_id: str = "") -> None:
        if disposition not in DISPOSITIONS:
            raise ValueError(f"unknown disposition {disposition!r}")
        self._append(
            {
                "event": "disposition",
                "run_id": run_id,
                "disposition": disposition,
                "user_id": user_id,
                "at": datetime.now(UTC).isoformat(),
            }
        )

    def load(self) -> list[dict]:
        """Runs with their latest disposition applied."""
        if not self.path.exists():
            return []
        runs: dict[str, dict] = {}
        for line in self.path.read_text(encoding="utf-8").splitlines():
            item = json.loads(line)
            if item["event"] == "run":
                runs[item["run_id"]] = item
            elif item["run_id"] in runs:
                runs[item["run_id"]]["disposition"] = item["disposition"]
        return list(runs.values())
