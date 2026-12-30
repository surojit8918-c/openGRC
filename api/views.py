
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from accounts.models import Membership
from projects.models import Project, ProjectStatusHistory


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
