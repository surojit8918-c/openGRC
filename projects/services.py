
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from accounts.permissions import user_has_org_role
from accounts.models import Membership
from projects.models import Project, ProjectType, ProjectMembership
from projects.validators import (
    get_default_labels,
    get_default_rating_scale,
    get_default_rounds,
)
from django.utils import timezone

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

# 5. Do not allow archived ProjectTypes
    if project_type.is_archived:
     raise ValidationError(
        "This project type is archived and cannot be used."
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

def create_project_type(
    *,
    organization,
    actor,
    name,
    description="",
    labels=None,
    rating_scale=None,
    rounds=None,
    custom_fields=None,
):
    """
    Create an organization-specific ProjectType.

    Only active Admins and Project Managers can create one.
    """

    with transaction.atomic():
        if not actor.is_authenticated:
            raise PermissionDenied("Authentication is required.")

        allowed_roles = [
            Membership.Role.ADMIN,
            Membership.Role.PROJECT_MANAGER,
        ]

        if not user_has_org_role(actor, organization, allowed_roles):
            raise PermissionDenied(
                "You do not have permission to create a project type."
            )

        name = name.strip()

        if not name:
            raise ValidationError({"name": "Project type name is required."})

        project_type = ProjectType(
            organization=organization,
            name=name,
            description=description.strip(),
            labels=get_default_labels() if labels is None else labels,
            rating_scale=get_default_rating_scale() if rating_scale is None else rating_scale,
            rounds=get_default_rounds() if rounds is None else rounds,
            custom_fields=[] if custom_fields is None else custom_fields,
            created_by=actor,
            updated_by=actor,
        )

        project_type.full_clean()
        project_type.save()

        return project_type


def update_project_type(
    *,
    project_type,
    actor,
    name=None,
    description=None,
    labels=None,
    rating_scale=None,
    rounds=None,
    custom_fields=None,
):
    """
    Update an existing ProjectType.

    Only active Admins and Project Managers can update it.
    """

    with transaction.atomic():
        if not actor.is_authenticated:
            raise PermissionDenied("Authentication is required.")

        try:
            project_type = ProjectType.objects.select_for_update().get(
                pk=project_type.pk
            )
        except ProjectType.DoesNotExist:
            raise ValidationError("Project type does not exist.")

        allowed_roles = [
            Membership.Role.ADMIN,
            Membership.Role.PROJECT_MANAGER,
        ]

        if not user_has_org_role(
            actor,
            project_type.organization,
            allowed_roles,
        ):
            raise PermissionDenied(
                "You do not have permission to update this project type."
            )

        if name is not None:
            name = name.strip()

            if not name:
                raise ValidationError(
                    {"name": "Project type name cannot be blank."}
                )

            project_type.name = name

        if description is not None:
            project_type.description = description.strip()

        if labels is not None:
            project_type.labels = labels

        if rating_scale is not None:
            project_type.rating_scale = rating_scale

        if rounds is not None:
            project_type.rounds = rounds

        if custom_fields is not None:
            project_type.custom_fields = custom_fields

        project_type.updated_by = actor

        project_type.full_clean()
        project_type.save()

        return project_type



def list_project_types(
    *,
    organization,
    actor,
    include_inactive=False,
    include_archived=False,
):
    """
    List ProjectTypes belonging to an organization.

    Only Admins and Project Managers can include inactive
    or archived ProjectTypes.
    """

    if not getattr(actor, "is_authenticated", False):
        raise PermissionDenied("Authentication is required.")

    view_roles = [
        Membership.Role.ADMIN,
        Membership.Role.PROJECT_MANAGER,
        Membership.Role.AUDITOR,
        Membership.Role.VIEWER,
    ]

    if not user_has_org_role(actor, organization, view_roles):
        raise PermissionDenied(
            "You do not have permission to view project types."
        )

    management_roles = [
        Membership.Role.ADMIN,
        Membership.Role.PROJECT_MANAGER,
    ]

    if include_inactive or include_archived:
        if not user_has_org_role(
            actor, organization, management_roles
        ):
            raise PermissionDenied(
                "Only Admins and Project Managers can view inactive "
                "or archived project types."
            )

    queryset = ProjectType.objects.filter(
        organization=organization,
    )

    if not include_archived:
        queryset = queryset.filter(is_archived=False)

    if not include_inactive:
        queryset = queryset.filter(is_active=True)

    return queryset.order_by("name")



def activate_project_type(*, project_type, actor):
    """
    Activate an inactive ProjectType.

    Only active Admins and Project Managers can activate it.
    """

    with transaction.atomic():
        if not actor.is_authenticated:
            raise PermissionDenied("Authentication is required.")

        try:
            project_type = ProjectType.objects.select_for_update().get(
                pk=project_type.pk
            )
        except ProjectType.DoesNotExist:
            raise ValidationError("Project type does not exist.")

        allowed_roles = [
            Membership.Role.ADMIN,
            Membership.Role.PROJECT_MANAGER,
        ]

        if not user_has_org_role(
            actor,
            project_type.organization,
            allowed_roles,
        ):
            raise PermissionDenied(
                "You do not have permission to activate this project type."
            )

        if project_type.is_active:
            return project_type

        project_type.is_active = True
        project_type.updated_by = actor

        project_type.full_clean()
        project_type.save(
            update_fields=["is_active", "updated_by", "updated_at"]
        )

        return project_type


def deactivate_project_type(*, project_type, actor):
    """
    Deactivate an active ProjectType.

    Only active Admins and Project Managers can deactivate it.
    """

    with transaction.atomic():
        if not actor.is_authenticated:
            raise PermissionDenied("Authentication is required.")

        try:
            project_type = ProjectType.objects.select_for_update().get(
                pk=project_type.pk
            )
        except ProjectType.DoesNotExist:
            raise ValidationError("Project type does not exist.")

        allowed_roles = [
            Membership.Role.ADMIN,
            Membership.Role.PROJECT_MANAGER,
        ]

        if not user_has_org_role(
            actor,
            project_type.organization,
            allowed_roles,
        ):
            raise PermissionDenied(
                "You do not have permission to deactivate this project type."
            )

        if not project_type.is_active:
            return project_type

        project_type.is_active = False
        project_type.updated_by = actor

        project_type.full_clean()
        project_type.save(
            update_fields=["is_active", "updated_by", "updated_at"]
        )

        return project_type


def archive_project_type(*, project_type, actor):
    """
    Archive a ProjectType.
    Only active Admins and Project Managers can archive it.
    """
    with transaction.atomic():
        if not getattr(actor, "is_authenticated", False):
            raise PermissionDenied("Authentication is required.")

        try:
            project_type = ProjectType.objects.select_for_update().get(
                pk=project_type.pk
            )
        except ProjectType.DoesNotExist:
            raise ValidationError("Project type does not exist.")

        allowed_roles = [
            Membership.Role.ADMIN,
            Membership.Role.PROJECT_MANAGER,
        ]

        if not user_has_org_role(
            actor, project_type.organization, allowed_roles
        ):
            raise PermissionDenied(
                "You do not have permission to archive this project type."
            )

        if project_type.is_archived:
            return project_type

        project_type.is_archived = True
        project_type.archived_at = timezone.now()
        project_type.archived_by = actor
        project_type.updated_by = actor

        project_type.save(
            update_fields=[
                "is_archived",
                "archived_at",
                "archived_by",
                "updated_by",
                "updated_at",
            ]
        )

        return project_type


def restore_project_type(*, project_type, actor):
    """
    Restore an archived ProjectType.
    Its previous active/inactive state remains unchanged.
    """
    with transaction.atomic():
        if not getattr(actor, "is_authenticated", False):
            raise PermissionDenied("Authentication is required.")

        try:
            project_type = ProjectType.objects.select_for_update().get(
                pk=project_type.pk
            )
        except ProjectType.DoesNotExist:
            raise ValidationError("Project type does not exist.")

        allowed_roles = [
            Membership.Role.ADMIN,
            Membership.Role.PROJECT_MANAGER,
        ]

        if not user_has_org_role(
            actor, project_type.organization, allowed_roles
        ):
            raise PermissionDenied(
                "You do not have permission to restore this project type."
            )

        if not project_type.is_archived:
            return project_type

        project_type.is_archived = False
        project_type.archived_at = None
        project_type.archived_by = None
        project_type.updated_by = actor

        project_type.save(
            update_fields=[
                "is_archived",
                "archived_at",
                "archived_by",
                "updated_by",
                "updated_at",
            ]
        )

        return project_type
