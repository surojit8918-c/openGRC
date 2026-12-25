"""Server-side check for 'Run AI features': Admin, Project manager and Auditor only."""

from __future__ import annotations

from dataclasses import dataclass

from ai.common.errors import AIPermissionDenied

AI_ROLES = frozenset({"admin", "project_manager", "auditor"})


@dataclass(frozen=True)
class Actor:
    """Who is asking. `role` is the effective role on the project the record belongs to."""

    user_id: str
    role: str

    @classmethod
    def system(cls) -> Actor:
        return cls(user_id="system", role="system")


def require_role(actor: Actor, allowed: frozenset[str] = AI_ROLES) -> None:
    if actor.role not in allowed:
        raise AIPermissionDenied(f"role '{actor.role}' may not run this AI feature")
