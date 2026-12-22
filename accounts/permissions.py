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