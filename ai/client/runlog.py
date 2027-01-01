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
    attempts: int = 1
    retry_reason: str = ""  # why the first reply was rejected
    decided_by: str = ""  # who accepted, edited or discarded
    decided_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


def attribution(user_name: str) -> str:
    """The label an accepted record shows."""
    return f"AI-drafted, accepted by {user_name}"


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
                run.decided_by = user_id
                run.decided_at = datetime.now(UTC).isoformat()

    def get(self, run_id: str) -> AIRun | None:
        return next((r for r in self.runs if r.run_id == run_id), None)


class JsonlRunLog:
    def __init__(self, path: Path):
        self.path = Path(path)

    def _append(self, payload: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # if an earlier write was cut off, start a new line so this record is not glued to it
        if self.path.exists() and self.path.stat().st_size:
            with self.path.open("rb") as fh:
                fh.seek(-1, 2)
                payload_prefix = "" if fh.read(1) == b"\n" else "\n"
        else:
            payload_prefix = ""
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(payload_prefix)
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
        for line in self.path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                item = json.loads(line)
                run_id = item["run_id"]
                if item["event"] == "run":
                    runs[run_id] = item
                elif run_id in runs:
                    runs[run_id]["disposition"] = item["disposition"]
                    runs[run_id]["decided_by"] = item.get("user_id", "")
                    runs[run_id]["decided_at"] = item.get("at", "")
            except (ValueError, KeyError, TypeError):
                continue  # skip a damaged line, keep every other record
        return list(runs.values())


class TeeRunLog(MemoryRunLog):
    """Keeps runs in memory for the eval summary and also writes them to the permanent log."""

    def __init__(self, permanent: RunLog) -> None:
        super().__init__()
        self.permanent = permanent

    def record(self, run: AIRun) -> None:
        super().record(run)
        self.permanent.record(run)
