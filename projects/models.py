
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from projects.validators import (
    get_default_labels,
    get_default_rating_scale,
    get_default_rounds,
    validate_labels,
    validate_rating_scale,
    validate_rounds,
    validate_custom_fields,
)


class ProjectType(models.Model):
    """
    Organization-specific project type and configuration.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    organization = models.ForeignKey(
        "accounts.Organization",
        on_delete=models.PROTECT,
        related_name="project_types",
    )

    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)

    # Configurable project metadata
    labels = models.JSONField(default=get_default_labels, blank=True)
    rating_scale = models.JSONField(default=get_default_rating_scale, blank=True)
    rounds = models.JSONField(default=get_default_rounds, blank=True)
    custom_fields = models.JSONField(default=list, blank=True)

    is_active = models.BooleanField(default=True)
    is_archived = models.BooleanField(default=False)

    archived_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    archived_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="archived_project_types",
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_project_types",
    )

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_project_types",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "name"],
                name="unique_project_type_name_per_org",
            ),
        ]

    def __str__(self):
        return f"{self.organization.name} - {self.name}"

    def clean(self):
        super().clean()

        validate_labels(self.labels)
        validate_rating_scale(self.rating_scale)
        validate_rounds(self.rounds)
        validate_custom_fields(self.custom_fields)

class Project(models.Model):
    """
    Main project record belonging to an organization.
    """

    class Status(models.TextChoices):
        PLANNING = "PLANNING", "Planning"
        FIELDWORK = "FIELDWORK", "Fieldwork"
        REPORTING = "REPORTING", "Reporting"
        CLOSED = "CLOSED", "Closed"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    organization = models.ForeignKey(
        "accounts.Organization",
        on_delete=models.PROTECT,
        related_name="projects",
    )

    project_type = models.ForeignKey(
        ProjectType,
        on_delete=models.PROTECT,
        related_name="projects",
    )

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PLANNING,
    )
    # Pause and cancellation are separate from the main lifecycle.
    is_paused = models.BooleanField(default=False)
    is_cancelled = models.BooleanField(default=False)
    custom_fields = models.JSONField(default=dict, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_projects",
    )

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_projects",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Archive and soft-delete are separate operations.
    is_archived = models.BooleanField(default=False)
    archived_at = models.DateTimeField(null=True, blank=True)
    archived_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="archived_projects",
    )

    is_deleted = models.BooleanField(default=False)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="deleted_projects",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["organization", "status"],
                name="project_org_status_idx",
            ),
            models.Index(
                fields=["organization", "is_archived"],
                name="project_org_archive_idx",
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(start_date__isnull=True)
                    | Q(end_date__isnull=True)
                    | Q(end_date__gte=models.F("start_date"))
                ),
                name="project_end_date_after_start",
            ),
        ]

    def clean(self):
        super().clean()

        if (
            self.organization_id
            and self.project_type_id
            and self.project_type.organization_id != self.organization_id
        ):
            raise ValidationError({
                "project_type": (
                    "Project type must belong to the same organization."
                )
            })

        if (
            self.start_date
            and self.end_date
            and self.end_date < self.start_date
        ):
            raise ValidationError({
                "end_date": "End date cannot be before start date."
            })

    def __str__(self):
        return self.name

class ProjectStatusHistory(models.Model):
    """
    Audit record for project lifecycle and operational events.
    """

    class EventType(models.TextChoices):
        STATUS_CHANGED = "STATUS_CHANGED", "Status Changed"
        PAUSED = "PAUSED", "Paused"
        RESUMED = "RESUMED", "Resumed"
        CANCELLED = "CANCELLED", "Cancelled"
        REOPENED = "REOPENED", "Reopened"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="status_history",
    )

    event_type = models.CharField(
        max_length=20,
        choices=EventType.choices,
    )

    from_status = models.CharField(
        max_length=20,
        choices=Project.Status.choices,
        blank=True,
    )

    to_status = models.CharField(
        max_length=20,
        choices=Project.Status.choices,
        blank=True,
    )

    reason = models.TextField(blank=True)

    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="project_status_events",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.project.name} - {self.event_type}"


class ProjectMembership(models.Model):
    """
    Assigns a user to a project.

    Permissions are derived from organization membership and role.
    This model intentionally has no project-level role field.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="project_memberships",
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="project_assignments",
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "user"],
                name="unique_user_project_assignment",
            ),
        ]

    def clean(self):
        super().clean()

        if not self.project_id or not self.user_id:
            return

        from accounts.models import Membership

        has_active_membership = Membership.objects.filter(
            user_id=self.user_id,
            organization_id=self.project.organization_id,
            status=Membership.Status.ACTIVE,
        ).exists()

        if not has_active_membership:
            raise ValidationError({
                "user": (
                    "User must have an active membership "
                    "in the project's organization."
                )
            })

    def __str__(self):
        return f"{self.user.email} - {self.project.name}"
