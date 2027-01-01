"""Daily token budget. Records what each live call used and refuses a call that would go over.

Counted per model over a rolling 24 hours (the cautious reading of a daily limit), in a file that
every process on this machine shares. It cannot see use from other machines on the same Groq
account, so Groq's own 429 reply is still handled by the client.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path

from ai.common.errors import AIQuotaExhausted

DAY_S = 24 * 60 * 60


class UsageLedger:
    def __init__(self, path: Path, clock: Callable[[], float] = time.time):
        self.path = Path(path)
        self._clock = clock

    def _recent(self, model: str) -> list[tuple[float, int]]:
        """(time, tokens) for this model in the last 24 hours, oldest first."""
        if not self.path.exists():
            return []
        since = self._clock() - DAY_S
        rows = []
        for line in self.path.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                row = json.loads(line)
                if row["model"] == model and row["at"] > since:
                    rows.append((row["at"], int(row["tokens"])))
            except (ValueError, KeyError, TypeError):
                continue  # blank or half-written line
        return sorted(rows)

    def used(self, model: str) -> int:
        return sum(tokens for _, tokens in self._recent(model))

    def check(self, model: str, needed: int, limit: int) -> None:
        """Raise before a call that would pass the limit. A limit of 0 turns the check off."""
        if limit <= 0:
            return
        rows = self._recent(model)
        used = sum(tokens for _, tokens in rows)
        if used + needed <= limit:
            return
        # how long until enough of the oldest use is more than 24 hours old
        over, wait = used + needed - limit, float(DAY_S)
        for at, tokens in rows:
            over -= tokens
            if over <= 0:
                wait = at + DAY_S - self._clock()
                break
        raise AIQuotaExhausted(
            wait,
            f"daily token budget for {model}: {used:,} of {limit:,} used in 24 hours, "
            f"this call needs about {needed:,}. Room again in about {wait / 3600:.1f} hours",
        )

    def add(self, model: str, tokens: int) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write("\n" + json.dumps({"at": self._clock(), "model": model, "tokens": tokens}))
        except OSError:
            pass  # a full disk must not lose a reply that already arrived
