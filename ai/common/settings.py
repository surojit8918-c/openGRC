"""Settings come from environment variables (a .env file in dev). Model names live here only."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _flag(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class AISettings:
    groq_api_key: str = ""
    enabled: bool = True  # kill switch: AI off, core audit continues
    model_default: str = "openai/gpt-oss-120b"
    model_fast: str = "openai/gpt-oss-20b"
    judge_model: str = "openai/gpt-oss-120b"
    reasoning_effort: str = "low"  # "" disables the parameter
    temperature: float = 0.2
    timeout_s: float = 30.0
    max_rate_limit_retries: int = 2
    max_retry_wait_s: float = 65.0
    requests_per_minute: int = 30
    tokens_per_minute: int = 8000
    tokens_per_day: int = 200_000
    evidence_token_cap: int = 5000
    cache_enabled: bool = False
    cache_dir: Path = REPO_ROOT / ".ai_cache"
    runlog_path: Path = REPO_ROOT / "runtime" / "ai_runs.jsonl"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    @property
    def configured(self) -> bool:
        return bool(self.groq_api_key)

    def model_for(self, tier: str) -> str:
        return {"default": self.model_default, "fast": self.model_fast}[tier]

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None, *, load_dotenv: bool = True):
        if env is None:
            if load_dotenv:
                try:
                    from dotenv import load_dotenv as _load

                    _load(REPO_ROOT / ".env")
                except ImportError:  # python-dotenv is optional at runtime
                    pass
            env = os.environ
        d = cls()
        return cls(
            groq_api_key=env.get("GROQ_API_KEY", "").strip(),
            enabled=_flag(env.get("AI_ENABLED"), d.enabled),
            model_default=env.get("AI_MODEL_DEFAULT") or d.model_default,
            model_fast=env.get("AI_MODEL_FAST") or d.model_fast,
            judge_model=env.get("AI_JUDGE_MODEL") or d.judge_model,
            reasoning_effort=env.get("AI_REASONING_EFFORT", d.reasoning_effort),
            timeout_s=float(env.get("AI_TIMEOUT_SECONDS") or d.timeout_s),
            requests_per_minute=int(env.get("AI_REQUESTS_PER_MINUTE") or d.requests_per_minute),
            tokens_per_minute=int(env.get("AI_TOKENS_PER_MINUTE") or d.tokens_per_minute),
            tokens_per_day=int(env.get("AI_TOKENS_PER_DAY") or d.tokens_per_day),
            cache_enabled=_flag(env.get("AI_CACHE_ENABLED"), d.cache_enabled),
            embedding_model=env.get("AI_EMBEDDING_MODEL") or d.embedding_model,
        )
