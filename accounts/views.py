from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.views.decorators.http import require_http_methods

from .models import Organization, Membership
from .permissions import user_has_org_role
from .services import accept_invitation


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

@login_required
@require_http_methods(["GET", "POST"])
def invitation_accept(request, raw_token):
    if request.method == "POST":
        try:
            membership = accept_invitation(
                raw_token,
                request.user
            )

        except ValidationError as error:
            messages.error(request, " ".join(error.messages))
            return redirect("accounts:dashboard")

        except PermissionDenied as error:
            messages.error(request, str(error))
            return redirect("accounts:dashboard")

        messages.success(
            request,
            "You have successfully joined the organization."
        )

        return redirect(
            "accounts:organization_dashboard",
            organization_id=membership.organization_id
        )

    return render(
        request,
        "accounts/invitation_accept.html",
        {"raw_token": raw_token}
    )
