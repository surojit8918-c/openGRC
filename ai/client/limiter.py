"""Sliding-window limiter for requests per minute and tokens per minute.

The Groq free tier allows about 30 requests and 8,000 tokens a minute, so "Check all
samples" must pace itself. `acquire` blocks (sleeps) until the request fits.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from ai.common.errors import AIInputTooLarge

WINDOW_S = 60.0


class Ticket:
    def __init__(self, ts: float, tokens: int):
        self.ts = ts
        self.tokens = tokens

    def settle(self, actual_tokens: int) -> None:
        """Replace the estimate with the real count once the reply is in."""
        self.tokens = actual_tokens


class RateLimiter:
    def __init__(
        self,
        requests_per_minute: int,
        tokens_per_minute: int,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self.rpm = requests_per_minute
        self.tpm = tokens_per_minute
        self._clock = clock
        self._sleep = sleep
        self._tickets: list[Ticket] = []
        self._lock = threading.Lock()
        self.on_wait: Callable[[float, str], None] | None = None  # progress messages
        self.waited_s = 0.0  # total time spent pacing, for the eval timer

    def acquire(self, tokens: int) -> Ticket:
        if tokens > self.tpm:
            raise AIInputTooLarge(f"request needs about {tokens} tokens, limit is {self.tpm}/min")
        while True:
            with self._lock:
                now = self._clock()
                self._tickets = [t for t in self._tickets if now - t.ts < WINDOW_S]
                used = sum(t.tokens for t in self._tickets)
                if len(self._tickets) < self.rpm and used + tokens <= self.tpm:
                    ticket = Ticket(now, tokens)
                    self._tickets.append(ticket)
                    return ticket
                wait = max(0.05, self._tickets[0].ts + WINDOW_S - now)
            if self.on_wait and wait >= 1:
                self.on_wait(wait, "pacing under the per-minute limit")
            self._sleep(wait)
            self.waited_s += wait
