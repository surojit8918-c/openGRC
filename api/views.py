
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from accounts.models import Membership
from projects.models import (
    Project,
    ProjectStatusHistory,
    ProjectMembership,
)
from django.db.models import Prefetch


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    return Response(
        {
            "status": "success",
            "message": "openGRC API is running",
            "version": "v1",
        },
        status=status.HTTP_200_OK,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def project_status_history(request, project_id):
    """
    Return the audit history of a project.

    Only active members of the project's organization can view it.
    """

    try:
        project = Project.objects.get(id=project_id)
    except Project.DoesNotExist:
        return Response(
            {"status": "error", "message": "Project not found."},
            status=status.HTTP_404_NOT_FOUND,
        )

    membership = Membership.objects.filter(
        user=request.user,
        organization=project.organization,
    ).first()

    # No membership: hide the project's existence.
    if membership is None:
        return Response(
            {"status": "error", "message": "Project not found."},
            status=status.HTTP_404_NOT_FOUND,
        )

    # Existing but inactive/leaver membership: deny access.
    if membership.status != Membership.Status.ACTIVE:
        return Response(
            {"status": "error", "message": "You do not have access to this project."},
            status=status.HTTP_403_FORBIDDEN,
        )

    history_records = ProjectStatusHistory.objects.filter(
        project=project
    ).select_related("changed_by")

    results = [
        {
            "id": str(record.id),
            "event_type": record.event_type,
            "from_status": record.from_status,
            "to_status": record.to_status,
            "reason": record.reason,
            "changed_by": (
                record.changed_by.email
                if record.changed_by else None
            ),
            "created_at": record.created_at.isoformat(),
        }
        for record in history_records
    ]

    return Response(
        {
            "status": "success",
            "results": results,
        },
        status=status.HTTP_200_OK,
    )

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def project_details(request, project_id):
    """
    Return project details to active organization members.

    Archived projects are visible only to ADMIN and PROJECT_MANAGER.
    """

    project = (
        Project.objects
        .select_related(
            "organization",
            "project_type",
            "created_by",
            "updated_by",
        )
        .filter(
            id=project_id,
            is_deleted=False,
        )
        .first()
    )

    if project is None:
        return Response(
            {
                "status": "error",
                "message": "Project not found.",
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    membership = Membership.objects.filter(
        user=request.user,
        organization=project.organization,
    ).first()

    if membership is None:
        return Response(
            {
                "status": "error",
                "message": "Project not found.",
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    if membership.status != Membership.Status.ACTIVE:
        return Response(
            {
                "status": "error",
                "message": "Active organization membership required.",
            },
            status=status.HTTP_403_FORBIDDEN,
        )

    if project.is_archived and membership.role not in [
        Membership.Role.ADMIN,
        Membership.Role.PROJECT_MANAGER,
    ]:
        return Response(
            {
                "status": "error",
                "message": "Project not found.",
            },
            status=status.HTTP_404_NOT_FOUND,
        )

    active_user_ids = Membership.objects.filter(
        organization=project.organization,
        status=Membership.Status.ACTIVE,
    ).values("user_id")

    project_memberships = (
        ProjectMembership.objects
        .filter(
            project=project,
            user_id__in=active_user_ids,
        )
        .select_related("user")
    )

    members = [
        {
            "id": str(item.user.id),
            "email": item.user.email,
            "first_name": item.user.first_name,
            "last_name": item.user.last_name,
        }
        for item in project_memberships
    ]

    data = {
        "id": str(project.id),
        "name": project.name,
        "description": project.description,
        "organization": {
            "id": str(project.organization.id),
            "name": project.organization.name,
        },
        "project_type": {
            "id": str(project.project_type.id),
            "name": project.project_type.name,
        },
        "status": project.status,
        "is_paused": project.is_paused,
        "is_cancelled": project.is_cancelled,
        "start_date": project.start_date,
        "end_date": project.end_date,
        "custom_fields": project.custom_fields,
        "members": members,
        "created_by": (
            project.created_by.email
            if project.created_by else None
        ),
        "updated_by": (
            project.updated_by.email
            if project.updated_by else None
        ),
        "created_at": project.created_at,
        "updated_at": project.updated_at,
    }

    return Response(
        {
            "status": "success",
            "data": data,
        },
        status=status.HTTP_200_OK,
    )