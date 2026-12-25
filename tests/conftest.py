from __future__ import annotations

import json
from dataclasses import replace

import pytest

from ai.client.client import AIClient
from ai.client.fake import FakeTransport
from ai.client.limiter import RateLimiter
from ai.client.runlog import MemoryRunLog
from ai.common.permissions import Actor
from ai.common.settings import AISettings

AUDITOR = Actor("u-auditor", "auditor")
MANAGER = Actor("u-manager", "project_manager")
VIEWER = Actor("u-viewer", "viewer")
BUSINESS = Actor("u-biz", "business_user")


@pytest.fixture
def settings(tmp_path) -> AISettings:
    return AISettings(
        groq_api_key="test-key",
        cache_dir=tmp_path / "cache",
        runlog_path=tmp_path / "runs.jsonl",
    )


@pytest.fixture
def sleeps() -> list[float]:
    return []


@pytest.fixture
def make_client(settings, sleeps):
    """make_client([reply, reply, ...]) -> (AIClient, FakeTransport, MemoryRunLog). No network."""

    def _make(replies=None, **overrides):
        transport = FakeTransport(replies=replies)
        runlog = MemoryRunLog()
        s = replace(settings, **overrides) if overrides else settings
        client = AIClient(
            s,
            transport=transport,
            runlog=runlog,
            limiter=RateLimiter(10**6, 10**9, sleep=sleeps.append),
            sleep=sleeps.append,
        )
        return client, transport, runlog

    return _make


def j(obj) -> str:
    return json.dumps(obj)
