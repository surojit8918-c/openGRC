
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from accounts.models import Membership
from projects.models import Project, ProjectType, ProjectMembership


@transaction.atomic
def create_project(
    *,
    organization,
    actor,
    project_type,
    name,
    description="",
    start_date=None,
    end_date=None,
    custom_fields=None,
):
    """
    Create a project inside an organization.

    Only active ADMIN and PROJECT_MANAGER members
    can create projects in their organization.
    """

    # 1. Authentication check
    if not getattr(actor, "is_authenticated", False):
        raise PermissionDenied(
            "You must be logged in to create a project."
        )

    # 2. Check active organization membership
    membership = Membership.objects.filter(
        user=actor,
        organization=organization,
        status=Membership.Status.ACTIVE,
    ).first()

    if membership is None:
        raise PermissionDenied(
            "You are not an active member of this organization."
        )

    # 3. Check organization role
    allowed_roles = [
        Membership.Role.ADMIN,
        Membership.Role.PROJECT_MANAGER,
    ]

    if membership.role not in allowed_roles:
        raise PermissionDenied(
            "You do not have permission to create projects."
        )

    # 4. Verify ProjectType belongs to this organization
    try:
        project_type = ProjectType.objects.get(
            pk=project_type.pk,
            organization=organization,
        )
    except ProjectType.DoesNotExist:
        raise ValidationError(
            "Project type does not belong to this organization."
        )

    # 5. Do not allow inactive ProjectTypes
    if not project_type.is_active:
        raise ValidationError(
            "This project type is inactive."
        )

    # 6. Build the project instance
    project = Project(
        organization=organization,
        project_type=project_type,
        name=name.strip() if isinstance(name, str) else name,
        description=description,
        start_date=start_date,
        end_date=end_date,
        custom_fields=(
            custom_fields if custom_fields is not None else {}
        ),
        created_by=actor,
    )

    # 7. Run model validation before saving
    project.full_clean()

    # 8. Save to database
    project.save()

    return project


@transaction.atomic
def assign_user_to_project(
    *,
    project,
    actor,
    user,
):
    """
    Assign an active organization member to a project.

    Only ADMIN and PROJECT_MANAGER can manage assignments.
    """

    # 1. Authentication check
    if not getattr(actor, "is_authenticated", False):
        raise PermissionDenied(
            "You must be logged in to assign a user."
        )

    # 2. Lock the project row to serialize assignment operations
    try:
        project = Project.objects.select_for_update().get(
            pk=project.pk
        )
    except Project.DoesNotExist:
        raise ValidationError("Project does not exist.")

    # 3. Archived or deleted projects cannot receive new assignments
    if project.is_archived:
        raise ValidationError(
            "Cannot assign users to an archived project."
        )

    if project.is_deleted:
        raise ValidationError(
            "Cannot assign users to a deleted project."
        )

    # 4. Check actor's active organization membership
    actor_membership = Membership.objects.filter(
        user=actor,
        organization=project.organization,
        status=Membership.Status.ACTIVE,
    ).first()

    if actor_membership is None:
        raise PermissionDenied(
            "You are not an active member of this organization."
        )

    # 5. Check actor's role
    allowed_roles = [
        Membership.Role.ADMIN,
        Membership.Role.PROJECT_MANAGER,
    ]

    if actor_membership.role not in allowed_roles:
        raise PermissionDenied(
            "You do not have permission to assign project members."
        )

    # 6. Check target user's active organization membership
    target_membership = Membership.objects.filter(
        user=user,
        organization=project.organization,
        status=Membership.Status.ACTIVE,
    ).first()

    if target_membership is None:
        raise ValidationError(
            "The user must be an active member of this organization."
        )

    # 7. Prevent duplicate assignments
    if ProjectMembership.objects.filter(
        project=project,
        user=user,
    ).exists():
        raise ValidationError(
            "This user is already assigned to this project."
        )

    # 8. Create and validate assignment
    assignment = ProjectMembership(
        project=project,
        user=user,
    )

    assignment.full_clean()
    assignment.save()

    return assignment


@transaction.atomic
def remove_user_from_project(
    *,
    project,
    actor,
    user,
):
    if not getattr(actor, "is_authenticated", False):
        raise PermissionDenied(
            "You must be logged in to remove a project member."
        )

    try:
        project = Project.objects.select_for_update().get(
            pk=project.pk
        )
    except Project.DoesNotExist:
        raise ValidationError("Project does not exist.")

    if project.is_deleted:
        raise ValidationError(
            "Cannot manage assignments of a deleted project."
        )

    actor_membership = Membership.objects.filter(
        user=actor,
        organization=project.organization,
        status=Membership.Status.ACTIVE,
    ).first()

    if actor_membership is None:
        raise PermissionDenied(
            "You are not an active member of this organization."
        )

    allowed_roles = [
        Membership.Role.ADMIN,
        Membership.Role.PROJECT_MANAGER,
    ]

    if actor_membership.role not in allowed_roles:
        raise PermissionDenied(
            "You do not have permission to remove project members."
        )

    try:
        assignment = ProjectMembership.objects.select_for_update().get(
            project=project,
            user=user,
        )
    except ProjectMembership.DoesNotExist:
        raise ValidationError(
            "This user is not assigned to the project."
        )

    assignment.delete()

    return True

