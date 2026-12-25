"""'Similar issues' panel: the 5 closest issues from projects the user can see.

This in-memory index has the same shape the Postgres version will have: vectors are stored
with each issue's organization and project, and every search filters by organization and the
projects the user may see before ranking. In the app, replace `IssueIndex` storage with a
pgvector column and `ORDER BY embedding <=> query`, keeping `search`'s signature.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ai.similar_issues.embedders import Embedder


@dataclass
class IndexedIssue:
    issue_id: str
    organization_id: str
    project_id: str
    title: str
    condition: str
    vector: list[float]


@dataclass
class SimilarIssue:
    issue_id: str
    title: str
    project_id: str
    score: float  # cosine similarity, 0 to 1 for normal text


def issue_text(title: str, condition: str) -> str:
    """What gets embedded: the issue's title and condition."""
    return f"{title}. {condition}"


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


class IssueIndex:
    def __init__(self, embedder: Embedder):
        self.embedder = embedder
        self._items: dict[str, IndexedIssue] = {}

    def __len__(self) -> int:
        return len(self._items)

    def upsert(self, *, issue_id: str, organization_id: str, project_id: str,
               title: str, condition: str) -> None:  # fmt: skip
        vector = self.embedder.embed([issue_text(title, condition)])[0]
        self._items[issue_id] = IndexedIssue(issue_id, organization_id, project_id, title,
                                             condition, vector)  # fmt: skip

    def upsert_many(self, issues: list[dict]) -> None:
        vectors = self.embedder.embed([issue_text(i["title"], i["condition"]) for i in issues])
        for i, v in zip(issues, vectors, strict=True):
            self._items[i["issue_id"]] = IndexedIssue(
                i["issue_id"], i["organization_id"], i["project_id"], i["title"], i["condition"], v
            )

    def remove(self, issue_id: str) -> None:
        self._items.pop(issue_id, None)

    def search(
        self,
        *,
        title: str,
        condition: str,
        organization_id: str,
        visible_project_ids: set[str],
        exclude_issue_id: str = "",
        k: int = 5,
        min_score: float | None = None,
    ) -> list[SimilarIssue]:
        """Closest issues in this organization, from projects the user can see only."""
        query = self.embedder.embed([issue_text(title, condition)])[0]
        scored = []
        for item in self._items.values():
            if item.organization_id != organization_id:
                continue
            if item.project_id not in visible_project_ids or item.issue_id == exclude_issue_id:
                continue
            scored.append(SimilarIssue(item.issue_id, item.title, item.project_id,
                                       round(_cosine(query, item.vector), 4)))  # fmt: skip
        scored.sort(key=lambda s: s.score, reverse=True)
        if min_score is not None:
            scored = [s for s in scored if s.score >= min_score]
        return scored[:k]
