from .models import Membership


def user_has_org_role(user, organization, allowed_roles):
    if not user.is_authenticated:
        return False

    return Membership.objects.filter(
        user=user,
        organization=organization,
        role__in=allowed_roles,
        status=Membership.Status.ACTIVE
    ).exists()
def can_invite_role(inviter_role, invited_role):
    """
    Check whether an organization member can invite
    another user with the requested role.
    """

    if inviter_role == Membership.Role.ADMIN:
        return invited_role in Membership.Role.values

    if inviter_role == Membership.Role.PROJECT_MANAGER:
        allowed_roles = [
            Membership.Role.AUDITOR,
            Membership.Role.VIEWER,
            Membership.Role.BUSINESS_USER,
        ]
        return invited_role in allowed_roles

    return False