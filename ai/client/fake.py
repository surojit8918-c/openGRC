"""Fake transport for unit tests, CI and offline runs. It never touches the network.

Replies come from, in order: a queue given by the test, or a saved reply file at
`<saved_dir>/<feature>/<record_id>.json`.
"""

from __future__ import annotations

import json
from collections import deque
from pathlib import Path
from typing import Any

from ai.client.transport import ChatCall, RawReply
from ai.common.tokens import estimate_tokens


class FakeTransport:
    def __init__(self, replies: list[Any] | None = None, saved_dir: Path | None = None):
        """`replies` items: dict or str (a reply), an Exception (raised), or a callable(call)."""
        self.queue: deque[Any] = deque(replies or [])
        self.saved_dir = Path(saved_dir) if saved_dir else None
        self.calls: list[ChatCall] = []

    def chat(self, call: ChatCall) -> RawReply:
        self.calls.append(call)
        if self.queue:
            item = self.queue.popleft()
        elif self.saved_dir is not None:
            item = self._saved(call)
        else:
            raise AssertionError("FakeTransport has no reply left for this call")
        if callable(item):
            item = item(call)
        if isinstance(item, Exception):
            raise item
        text = item if isinstance(item, str) else json.dumps(item)
        return RawReply(
            text=text,
            input_tokens=estimate_tokens(" ".join(m["content"] for m in call.messages)),
            output_tokens=estimate_tokens(text),
        )

    def _saved(self, call: ChatCall) -> Any:
        feature = call.meta.get("feature", "")
        record_id = call.meta.get("record_id", "")
        path = self.saved_dir / feature / f"{record_id}.json"
        if not path.exists():
            raise AssertionError(f"no saved reply at {path}")
        return json.loads(path.read_text(encoding="utf-8"))
