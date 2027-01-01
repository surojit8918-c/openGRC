"""Embedders turn text into unit-length vectors (384 numbers, like all-MiniLM-L6-v2).

SentenceTransformerEmbedder is the real one (local model on CPU, no Groq).
HashingEmbedder is an offline stand-in for tests and for machines without PyTorch. It
matches on shared words and word parts, so it is useful for plumbing and rough checks but
is NOT a substitute for the real model when measuring the pass mark.
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

from ai.common.errors import AINotConfigured

DIM = 384
_STOP = {"a", "an", "the", "of", "to", "and", "or", "for", "in", "on", "by", "is", "are", "was",
         "were", "be", "that", "with", "as", "at", "it", "this", "from", "than", "not"}  # fmt: skip


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


def _stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


class HashingEmbedder:
    name = "hashing-384"

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]

    def _one(self, text: str) -> list[float]:
        vec = [0.0] * DIM
        words = [_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOP]
        features = list(words)
        for w in words:  # word parts help with spelling and word-form differences
            padded = f"#{w}#"
            features += [padded[i : i + 4] for i in range(len(padded) - 3)]
        for f in features:
            digest = hashlib.md5(f.encode()).digest()
            idx = int.from_bytes(digest[:4], "big") % DIM
            vec[idx] += 1.0 if digest[4] % 2 else -1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        from sentence_transformers import SentenceTransformer  # heavy import, kept lazy

        self.name = model_name
        self._model = SentenceTransformer(model_name, device="cpu")

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self._model.encode(texts, normalize_embeddings=True).tolist()


def get_embedder(
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2", *, allow_fallback: bool = False
) -> Embedder:
    """The real local model. The offline stand-in is used only when explicitly allowed, so the
    app can never show weaker results without anyone knowing."""
    try:
        return SentenceTransformerEmbedder(model_name)
    except ImportError as exc:
        if allow_fallback:
            return HashingEmbedder()
        raise AINotConfigured(
            "sentence-transformers is not installed: pip install -r requirements-embeddings.txt"
        ) from exc
