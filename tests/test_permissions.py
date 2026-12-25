import pytest

from ai.common.errors import AIPermissionDenied
from ai.common.permissions import Actor
from ai.registry import GROQ_FEATURES
from tests.conftest import BUSINESS, VIEWER


@pytest.mark.parametrize("name", list(GROQ_FEATURES))
@pytest.mark.parametrize("actor", [VIEWER, BUSINESS])
def test_viewers_and_business_users_cannot_run_ai(make_client, name, actor):
    client, transport, _ = make_client([])
    feature = GROQ_FEATURES[name].feature(client)
    with pytest.raises(AIPermissionDenied):
        feature.authorize(actor)
    assert transport.calls == []


@pytest.mark.parametrize("role", ["admin", "project_manager", "auditor"])
def test_audit_roles_are_allowed(make_client, role):
    client, _, _ = make_client([])
    for entry in GROQ_FEATURES.values():
        entry.feature(client).authorize(Actor("u", role))


def test_only_the_action_checker_accepts_the_system_actor(make_client):
    client, _, _ = make_client([])
    for name, entry in GROQ_FEATURES.items():
        feature = entry.feature(client)
        if name == "action_checker":
            feature.authorize(Actor.system())
        else:
            with pytest.raises(AIPermissionDenied):
                feature.authorize(Actor.system())
