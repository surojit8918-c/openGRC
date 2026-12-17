
from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required

from .models import Organization, Membership
from .permissions import user_has_org_role


@login_required
def dashboard(request):
    return render(request, "accounts/dashboard.html")


@login_required
def organization_dashboard(request, organization_id):
    organization = get_object_or_404(
        Organization,
        id=organization_id
    )

    allowed_roles = [
        Membership.Role.ADMIN,
        Membership.Role.PROJECT_MANAGER,
        Membership.Role.AUDITOR,
        Membership.Role.VIEWER,
        Membership.Role.BUSINESS_USER,
    ]

    has_access = user_has_org_role(
        request.user,
        organization,
        allowed_roles
    )

    if not has_access:
        return render(
            request,
            "403.html",
            status=403
        )

    return render(
        request,
        "accounts/organization_dashboard.html",
        {"organization": organization}
    )
