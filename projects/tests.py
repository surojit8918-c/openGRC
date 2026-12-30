
from django.db import IntegrityError, transaction


import copy

from projects.validators import (
    DEFAULT_RATING_SCALE,
    validate_rating_scale,
    validate_labels,
    validate_custom_fields,
    validate_rounds,
)
from projects.models import (
    Project,
    ProjectMembership,
    ProjectType,
    ProjectStatusHistory,
)


from django.test import TestCase

from accounts.models import Membership, Organization, User




from django.core.exceptions import PermissionDenied, ValidationError


from projects.services import (
    create_project,
    create_project_type,
    update_project_type,
    list_project_types,
    activate_project_type,
    deactivate_project_type,
    assign_user_to_project,
    remove_user_from_project,
    archive_project_type,
    restore_project_type,
    change_project_status,
    pause_project,
    resume_project,
    cancel_project,
    reopen_project,
)

class ProjectModelTests(TestCase):
    def setUp(self):
        """Create common test data for every test."""
        self.organization = Organization.objects.create(
            name="Test Organization"
        )

        self.user = User.objects.create_user(
            email="tester@example.com",
            password="TestPassword123!",
        )

        self.project_type = ProjectType.objects.create(
            organization=self.organization,
            name="Internal Audit",
        )

        self.project = Project.objects.create(
            organization=self.organization,
            project_type=self.project_type,
            name="Q1 Internal Audit",
        )

    def test_project_uses_uuid_primary_key(self):
        """Project primary key should be a UUID."""
        import uuid

        self.assertIsInstance(self.project.id, uuid.UUID)

    def test_project_type_uses_uuid_primary_key(self):
        """ProjectType primary key should be a UUID."""
        import uuid

        self.assertIsInstance(self.project_type.id, uuid.UUID)

    def test_duplicate_project_type_name_in_same_org_is_rejected(self):
        """An organization cannot have duplicate ProjectType names."""
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ProjectType.objects.create(
                    organization=self.organization,
                    name="Internal Audit",
                )

    def test_same_project_type_name_allowed_in_different_org(self):
        """Different organizations can reuse a ProjectType name."""
        another_org = Organization.objects.create(
            name="Another Organization"
        )

        another_type = ProjectType.objects.create(
            organization=another_org,
            name="Internal Audit",
        )

        self.assertEqual(another_type.name, "Internal Audit")

    def test_project_type_must_belong_to_same_org(self):
        """Project cannot use another organization's ProjectType."""
        another_org = Organization.objects.create(
            name="Another Organization"
        )

        another_type = ProjectType.objects.create(
            organization=another_org,
            name="External Audit",
        )

        invalid_project = Project(
            organization=self.organization,
            project_type=another_type,
            name="Invalid Project",
        )

        with self.assertRaises(ValidationError):
            invalid_project.full_clean()

    def test_project_end_date_cannot_be_before_start_date(self):
        """End date must not be earlier than start date."""
        from datetime import date

        invalid_project = Project(
            organization=self.organization,
            project_type=self.project_type,
            name="Invalid Date Project",
            start_date=date(2026, 12, 20),
            end_date=date(2026, 12, 10),
        )

        with self.assertRaises(ValidationError):
            invalid_project.full_clean()


class ProjectMembershipTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name="Membership Test Organization"
        )

        self.user = User.objects.create_user(
            email="member@example.com",
            password="TestPassword123!",
        )

        self.project_type = ProjectType.objects.create(
            organization=self.organization,
            name="Compliance Audit",
        )

        self.project = Project.objects.create(
            organization=self.organization,
            project_type=self.project_type,
            name="Compliance Project",
        )

        Membership.objects.create(
            user=self.user,
            organization=self.organization,
            role="ADMIN",
            status="ACTIVE",
        )

    def test_active_org_member_can_be_assigned_to_project(self):
        """An active organization member can receive project assignment."""
        assignment = ProjectMembership(
            project=self.project,
            user=self.user,
        )

        assignment.full_clean()
        assignment.save()

        self.assertTrue(
            ProjectMembership.objects.filter(
                project=self.project,
                user=self.user,
            ).exists()
        )

    def test_duplicate_project_assignment_is_rejected(self):
        """The same user cannot be assigned twice to one project."""
        ProjectMembership.objects.create(
            project=self.project,
            user=self.user,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ProjectMembership.objects.create(
                    project=self.project,
                    user=self.user,
                )

    def test_user_without_active_org_membership_cannot_be_assigned(self):
        """A user without active org membership fails validation."""
        another_user = User.objects.create_user(
            email="outsider@example.com",
            password="TestPassword123!",
        )

        assignment = ProjectMembership(
            project=self.project,
            user=another_user,
        )

        with self.assertRaises(ValidationError):
            assignment.full_clean()

class CreateProjectServiceTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name="Service Test Organization"
        )

        self.admin = User.objects.create_user(
            email="admin@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        self.project_type = ProjectType.objects.create(
            organization=self.organization,
            name="Internal Audit",
        )

    def test_admin_can_create_project(self):
        project = create_project(
            organization=self.organization,
            actor=self.admin,
            project_type=self.project_type,
            name="Q1 Audit",
        )

        self.assertEqual(project.name, "Q1 Audit")
        self.assertEqual(project.created_by, self.admin)
        self.assertEqual(
            project.organization,
            self.organization,
        )

    def test_project_manager_can_create_project(self):
        manager = User.objects.create_user(
            email="manager@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=manager,
            organization=self.organization,
            role=Membership.Role.PROJECT_MANAGER,
            status=Membership.Status.ACTIVE,
        )

        project = create_project(
            organization=self.organization,
            actor=manager,
            project_type=self.project_type,
            name="Manager Audit",
        )

        self.assertEqual(project.created_by, manager)

    def test_auditor_cannot_create_project(self):
        auditor = User.objects.create_user(
            email="auditor@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=auditor,
            organization=self.organization,
            role=Membership.Role.AUDITOR,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            create_project(
                organization=self.organization,
                actor=auditor,
                project_type=self.project_type,
                name="Unauthorized Audit",
            )

    def test_non_member_cannot_create_project(self):
        outsider = User.objects.create_user(
            email="outsider@example.com",
            password="TestPassword123!",
        )

        with self.assertRaises(PermissionDenied):
            create_project(
                organization=self.organization,
                actor=outsider,
                project_type=self.project_type,
                name="Outside Project",
            )

    def test_inactive_project_type_cannot_be_used(self):
        self.project_type.is_active = False
        self.project_type.save(update_fields=["is_active"])

        with self.assertRaises(ValidationError):
            create_project(
                organization=self.organization,
                actor=self.admin,
                project_type=self.project_type,
                name="Inactive Type Project",
            )

    def test_archived_project_type_cannot_be_used(self):
        self.project_type.is_archived = True
        self.project_type.save(update_fields=["is_archived"])

        with self.assertRaises(ValidationError):
            create_project(
                organization=self.organization,
                actor=self.admin,
                project_type=self.project_type,
                name="Archived Type Project",
            )

    def test_project_type_from_another_org_is_rejected(self):
        another_org = Organization.objects.create(
            name="Another Service Organization"
        )

        another_type = ProjectType.objects.create(
            organization=another_org,
            name="External Audit",
        )

        with self.assertRaises(ValidationError):
            create_project(
                organization=self.organization,
                actor=self.admin,
                project_type=another_type,
                name="Cross Organization Project",
            )

class AssignUserToProjectTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name="Assignment Test Organization"
        )

        self.admin = User.objects.create_user(
            email="assign-admin@example.com",
            password="TestPassword123!",
        )

        self.target_user = User.objects.create_user(
            email="target@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        Membership.objects.create(
            user=self.target_user,
            organization=self.organization,
            role=Membership.Role.AUDITOR,
            status=Membership.Status.ACTIVE,
        )

        self.project_type = ProjectType.objects.create(
            organization=self.organization,
            name="Assignment Audit",
        )

        self.project = Project.objects.create(
            organization=self.organization,
            project_type=self.project_type,
            name="Assignment Test Project",
        )

    def test_admin_can_assign_active_org_member(self):
        assignment = assign_user_to_project(
            project=self.project,
            actor=self.admin,
            user=self.target_user,
        )

        self.assertIsInstance(assignment, ProjectMembership)
        self.assertEqual(assignment.project, self.project)
        self.assertEqual(assignment.user, self.target_user)

    def test_project_manager_can_assign_member(self):
        manager = User.objects.create_user(
            email="assign-manager@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=manager,
            organization=self.organization,
            role=Membership.Role.PROJECT_MANAGER,
            status=Membership.Status.ACTIVE,
        )

        assignment = assign_user_to_project(
            project=self.project,
            actor=manager,
            user=self.target_user,
        )

        self.assertEqual(assignment.user, self.target_user)

    def test_auditor_cannot_assign_members(self):
        auditor = User.objects.create_user(
            email="assign-auditor@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=auditor,
            organization=self.organization,
            role=Membership.Role.AUDITOR,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            assign_user_to_project(
                project=self.project,
                actor=auditor,
                user=self.target_user,
            )

    def test_non_member_cannot_assign_members(self):
        outsider = User.objects.create_user(
            email="assign-outsider@example.com",
            password="TestPassword123!",
        )

        with self.assertRaises(PermissionDenied):
            assign_user_to_project(
                project=self.project,
                actor=outsider,
                user=self.target_user,
            )

    def test_user_without_active_org_membership_cannot_be_assigned(self):
        outsider = User.objects.create_user(
            email="target-outsider@example.com",
            password="TestPassword123!",
        )

        with self.assertRaises(ValidationError):
            assign_user_to_project(
                project=self.project,
                actor=self.admin,
                user=outsider,
            )

    def test_duplicate_assignment_is_rejected(self):
        assign_user_to_project(
            project=self.project,
            actor=self.admin,
            user=self.target_user,
        )

        with self.assertRaises(ValidationError):
            assign_user_to_project(
                project=self.project,
                actor=self.admin,
                user=self.target_user,
            )

    def test_archived_project_rejects_new_assignment(self):
        self.project.is_archived = True
        self.project.save(update_fields=["is_archived"])

        with self.assertRaises(ValidationError):
            assign_user_to_project(
                project=self.project,
                actor=self.admin,
                user=self.target_user,
            )

    def test_deleted_project_rejects_new_assignment(self):
        self.project.is_deleted = True
        self.project.save(update_fields=["is_deleted"])

        with self.assertRaises(ValidationError):
            assign_user_to_project(
                project=self.project,
                actor=self.admin,
                user=self.target_user,
            )

    def test_closed_project_rejects_new_assignment(self):
        self.project.status = Project.Status.CLOSED
        self.project.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            assign_user_to_project(
                project=self.project,
                actor=self.admin,
                user=self.target_user,
            )

    def test_cancelled_project_rejects_new_assignment(self):
        self.project.is_cancelled = True
        self.project.save(update_fields=["is_cancelled"])

        with self.assertRaises(ValidationError):
            assign_user_to_project(
                project=self.project,
                actor=self.admin,
                user=self.target_user,
            )

    def test_paused_project_allows_new_assignment(self):
        self.project.is_paused = True
        self.project.save(update_fields=["is_paused"])

        assignment = assign_user_to_project(
            project=self.project,
            actor=self.admin,
            user=self.target_user,
        )

        self.assertEqual(assignment.user, self.target_user)


class RemoveUserFromProjectTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name="Removal Test Organization"
        )

        self.admin = User.objects.create_user(
            email="removal-admin@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        self.target_user = User.objects.create_user(
            email="removal-target@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=self.target_user,
            organization=self.organization,
            role=Membership.Role.VIEWER,
            status=Membership.Status.ACTIVE,
        )

        self.project_type = ProjectType.objects.create(
            organization=self.organization,
            name="Removal Audit",
        )

        self.project = create_project(
            organization=self.organization,
            actor=self.admin,
            project_type=self.project_type,
            name="Removal Test Project",
        )

        self.assignment = assign_user_to_project(
            project=self.project,
            actor=self.admin,
            user=self.target_user,
        )

    def test_admin_can_remove_project_member(self):
        result = remove_user_from_project(
            project=self.project,
            actor=self.admin,
            user=self.target_user,
        )

        self.assertTrue(result)
        self.assertFalse(
            ProjectMembership.objects.filter(
                project=self.project,
                user=self.target_user,
            ).exists()
        )

    def test_removing_assignment_preserves_org_membership(self):
        remove_user_from_project(
            project=self.project,
            actor=self.admin,
            user=self.target_user,
        )

        self.assertTrue(
            Membership.objects.filter(
                user=self.target_user,
                organization=self.organization,
                status=Membership.Status.ACTIVE,
            ).exists()
        )

    def test_missing_assignment_raises_validation_error(self):
        another_user = User.objects.create_user(
            email="not-assigned@example.com",
            password="TestPassword123!",
        )

        with self.assertRaises(ValidationError):
            remove_user_from_project(
                project=self.project,
                actor=self.admin,
                user=another_user,
            )

    def test_deleted_project_rejects_removal(self):
        self.project.is_deleted = True
        self.project.save(update_fields=["is_deleted"])

        with self.assertRaises(ValidationError):
            remove_user_from_project(
                project=self.project,
                actor=self.admin,
                user=self.target_user,
            )

    def test_archived_project_rejects_removal(self):
        self.project.is_archived = True
        self.project.save(update_fields=["is_archived"])

        with self.assertRaises(ValidationError):
            remove_user_from_project(
                project=self.project,
                actor=self.admin,
                user=self.target_user,
            )

    def test_closed_project_rejects_removal(self):
        self.project.status = Project.Status.CLOSED
        self.project.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            remove_user_from_project(
                project=self.project,
                actor=self.admin,
                user=self.target_user,
            )

    def test_cancelled_project_rejects_member_removal(self):
        self.project.is_cancelled = True
        self.project.save(update_fields=["is_cancelled"])

        with self.assertRaises(ValidationError):
            remove_user_from_project(
                project=self.project,
                actor=self.admin,
                user=self.target_user,
            )

    def test_paused_project_allows_member_removal(self):
        self.project.is_paused = True
        self.project.save(update_fields=["is_paused"])

        result = remove_user_from_project(
            project=self.project,
            actor=self.admin,
            user=self.target_user,
        )

        self.assertTrue(result)


class CreateProjectTypeServiceTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name="ProjectType Test Organization"
        )

        self.admin = User.objects.create_user(
            email="ptadmin@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

    def test_admin_can_create_project_type(self):
        project_type = create_project_type(
            organization=self.organization,
            actor=self.admin,
            name="Vendor Risk Assessment",
            description="Assess vendor risks.",
        )

        self.assertEqual(project_type.name, "Vendor Risk Assessment")
        self.assertEqual(project_type.created_by, self.admin)
        self.assertEqual(project_type.updated_by, self.admin)
        self.assertEqual(project_type.organization, self.organization)

    def test_project_manager_can_create_project_type(self):
        manager = User.objects.create_user(
            email="ptmanager@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=manager,
            organization=self.organization,
            role=Membership.Role.PROJECT_MANAGER,
            status=Membership.Status.ACTIVE,
        )

        project_type = create_project_type(
            organization=self.organization,
            actor=manager,
            name="Manager Audit",
        )

        self.assertEqual(project_type.created_by, manager)

    def test_auditor_cannot_create_project_type(self):
        auditor = User.objects.create_user(
            email="ptauditor@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=auditor,
            organization=self.organization,
            role=Membership.Role.AUDITOR,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            create_project_type(
                organization=self.organization,
                actor=auditor,
                name="Unauthorized Type",
            )

    def test_viewer_cannot_create_project_type(self):
        viewer = User.objects.create_user(
            email="ptviewer@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=viewer,
            organization=self.organization,
            role=Membership.Role.VIEWER,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            create_project_type(
                organization=self.organization,
                actor=viewer,
                name="Viewer Type",
            )

    def test_non_member_cannot_create_project_type(self):
        outsider = User.objects.create_user(
            email="ptoutsider@example.com",
            password="TestPassword123!",
        )

        with self.assertRaises(PermissionDenied):
            create_project_type(
                organization=self.organization,
                actor=outsider,
                name="Outside Type",
            )

    def test_blank_name_is_rejected(self):
        with self.assertRaises(ValidationError):
            create_project_type(
                organization=self.organization,
                actor=self.admin,
                name="   ",
            )

    def test_duplicate_name_in_same_org_is_rejected(self):
        create_project_type(
            organization=self.organization,
            actor=self.admin,
            name="Internal Audit",
        )

        with self.assertRaises(ValidationError):
            create_project_type(
                organization=self.organization,
                actor=self.admin,
                name="Internal Audit",
            )

    def test_same_name_allowed_in_different_org(self):
        another_org = Organization.objects.create(
            name="Another ProjectType Organization"
        )

        another_admin = User.objects.create_user(
            email="anotherptadmin@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=another_admin,
            organization=another_org,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        first_type = create_project_type(
            organization=self.organization,
            actor=self.admin,
            name="Internal Audit",
        )

        second_type = create_project_type(
            organization=another_org,
            actor=another_admin,
            name="Internal Audit",
        )

        self.assertNotEqual(first_type.organization, second_type.organization)


class UpdateProjectTypeServiceTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name="Update ProjectType Organization"
        )

        self.admin = User.objects.create_user(
            email="updateadmin@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        self.project_type = ProjectType.objects.create(
            organization=self.organization,
            name="Internal Audit",
            description="Original description",
        )

    def test_admin_can_update_project_type(self):
        updated = update_project_type(
            project_type=self.project_type,
            actor=self.admin,
            name="Vendor Risk Assessment",
            description="Updated description",
        )

        self.assertEqual(updated.name, "Vendor Risk Assessment")
        self.assertEqual(updated.description, "Updated description")
        self.assertEqual(updated.updated_by, self.admin)

    def test_project_manager_can_update_project_type(self):
        manager = User.objects.create_user(
            email="updatemanager@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=manager,
            organization=self.organization,
            role=Membership.Role.PROJECT_MANAGER,
            status=Membership.Status.ACTIVE,
        )

        updated = update_project_type(
            project_type=self.project_type,
            actor=manager,
            name="Manager Updated Type",
        )

        self.assertEqual(updated.name, "Manager Updated Type")

    def test_auditor_cannot_update_project_type(self):
        auditor = User.objects.create_user(
            email="updateauditor@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=auditor,
            organization=self.organization,
            role=Membership.Role.AUDITOR,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            update_project_type(
                project_type=self.project_type,
                actor=auditor,
                name="Unauthorized Update",
            )

    def test_viewer_cannot_update_project_type(self):
        viewer = User.objects.create_user(
            email="updateviewer@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=viewer,
            organization=self.organization,
            role=Membership.Role.VIEWER,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            update_project_type(
                project_type=self.project_type,
                actor=viewer,
                name="Unauthorized Update",
            )

    def test_non_member_cannot_update_project_type(self):
        outsider = User.objects.create_user(
            email="updateoutsider@example.com",
            password="TestPassword123!",
        )

        with self.assertRaises(PermissionDenied):
            update_project_type(
                project_type=self.project_type,
                actor=outsider,
                name="Unauthorized Update",
            )

    def test_blank_name_is_rejected(self):
        with self.assertRaises(ValidationError):
            update_project_type(
                project_type=self.project_type,
                actor=self.admin,
                name="   ",
            )

    def test_duplicate_name_update_is_rejected(self):
        ProjectType.objects.create(
            organization=self.organization,
            name="Vendor Audit",
        )

        with self.assertRaises(ValidationError):
            update_project_type(
                project_type=self.project_type,
                actor=self.admin,
                name="Vendor Audit",
            )

    def test_json_configuration_fields_can_be_updated(self):
        updated_labels = {
            "project": "Engagement",
            "objective": "Objective",
            "risk": "Risk Level",
            "control": "Control",
            "control_test": "Control Test",
            "issue": "Finding",
            "action": "Remediation",
        }

        updated_rating_scale = [
            {
                "key": "low",
                "label": "Minor",
                "color_class": "success",
                "min_score": 1,
                "max_score": 4,
            },
            {
                "key": "medium",
                "label": "Moderate",
                "color_class": "info",
                "min_score": 5,
                "max_score": 9,
            },
            {
                "key": "high",
                "label": "Major",
                "color_class": "warning",
                "min_score": 10,
                "max_score": 14,
            },
            {
                "key": "critical",
                "label": "Severe",
                "color_class": "danger",
                "min_score": 15,
                "max_score": 25,
            },
        ]

        updated_rounds = [
            {
                "key": "round_1",
                "name": "Initial Testing",
            },
            {
                "key": "round_2",
                "name": "Final Testing",
            },
        ]

        updated_custom_fields = [
            {
                "name": "vendor_code",
                "label": "Vendor Code",
                "type": "text",
                "required": True,
                "default": None,
                "validation_rules": {},
                "display_order": 1,
            }
        ]

        updated = update_project_type(
            project_type=self.project_type,
            actor=self.admin,
            labels=updated_labels,
            rating_scale=updated_rating_scale,
            rounds=updated_rounds,
            custom_fields=updated_custom_fields,
        )

        self.assertEqual(updated.labels, updated_labels)
        self.assertEqual(updated.rating_scale, updated_rating_scale)
        self.assertEqual(updated.rounds, updated_rounds)
        self.assertEqual(updated.custom_fields, updated_custom_fields)


class ListProjectTypesServiceTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name="List ProjectType Organization"
        )

        self.admin = User.objects.create_user(
            email="listadmin@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        self.active_type = ProjectType.objects.create(
            organization=self.organization,
            name="Internal Audit",
            is_active=True,
        )

        self.inactive_type = ProjectType.objects.create(
            organization=self.organization,
            name="Old Compliance",
            is_active=False,
        )

    def test_admin_sees_only_active_types_by_default(self):
        result = list_project_types(
            organization=self.organization,
            actor=self.admin,
        )

        self.assertEqual(list(result), [self.active_type])

    def test_admin_can_include_inactive_types(self):
        result = list_project_types(
            organization=self.organization,
            actor=self.admin,
            include_inactive=True,
        )

        self.assertEqual(
            set(result),
            {self.active_type, self.inactive_type},
        )

    def test_project_manager_can_include_inactive_types(self):
        manager = User.objects.create_user(
            email="listmanager@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=manager,
            organization=self.organization,
            role=Membership.Role.PROJECT_MANAGER,
            status=Membership.Status.ACTIVE,
        )

        result = list_project_types(
            organization=self.organization,
            actor=manager,
            include_inactive=True,
        )

        self.assertEqual(result.count(), 2)

    def test_auditor_sees_only_active_types(self):
        auditor = User.objects.create_user(
            email="listauditor@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=auditor,
            organization=self.organization,
            role=Membership.Role.AUDITOR,
            status=Membership.Status.ACTIVE,
        )

        result = list_project_types(
            organization=self.organization,
            actor=auditor,
        )

        self.assertEqual(list(result), [self.active_type])

    def test_viewer_sees_only_active_types(self):
        viewer = User.objects.create_user(
            email="listviewer@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=viewer,
            organization=self.organization,
            role=Membership.Role.VIEWER,
            status=Membership.Status.ACTIVE,
        )

        result = list_project_types(
            organization=self.organization,
            actor=viewer,
        )

        self.assertEqual(list(result), [self.active_type])

    def test_auditor_cannot_include_inactive_types(self):
        auditor = User.objects.create_user(
            email="listblocked@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=auditor,
            organization=self.organization,
            role=Membership.Role.AUDITOR,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            list_project_types(
                organization=self.organization,
                actor=auditor,
                include_inactive=True,
            )

    def test_non_member_cannot_list_project_types(self):
        outsider = User.objects.create_user(
            email="listoutsider@example.com",
            password="TestPassword123!",
        )

        with self.assertRaises(PermissionDenied):
            list_project_types(
                organization=self.organization,
                actor=outsider,
            )

    def test_other_organization_types_are_not_returned(self):
        another_org = Organization.objects.create(
            name="Another List Organization"
        )

        ProjectType.objects.create(
            organization=another_org,
            name="External Audit",
        )

        result = list_project_types(
            organization=self.organization,
            actor=self.admin,
            include_inactive=True,
        )

        self.assertEqual(result.count(), 2)

        for project_type in result:
            self.assertEqual(
                project_type.organization,
                self.organization,
            )

    def test_archived_types_are_hidden_by_default(self):
        self.active_type.is_archived = True
        self.active_type.save(update_fields=["is_archived"])

        result = list_project_types(
            organization=self.organization,
            actor=self.admin,
        )

        self.assertEqual(list(result), [])

    def test_admin_can_include_archived_types(self):
        self.active_type.is_archived = True
        self.active_type.save(update_fields=["is_archived"])

        result = list_project_types(
            organization=self.organization,
            actor=self.admin,
            include_archived=True,
        )

        self.assertIn(self.active_type, result)
        self.assertNotIn(self.inactive_type, result)

    def test_admin_can_include_inactive_and_archived_types(self):
        self.active_type.is_archived = True
        self.active_type.save(update_fields=["is_archived"])

        result = list_project_types(
            organization=self.organization,
            actor=self.admin,
            include_inactive=True,
            include_archived=True,
        )

        self.assertEqual(result.count(), 2)

    def test_auditor_cannot_include_archived_types(self):
        auditor = User.objects.create_user(
            email="archiveblocked@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=auditor,
            organization=self.organization,
            role=Membership.Role.AUDITOR,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            list_project_types(
                organization=self.organization,
                actor=auditor,
                include_archived=True,
            )


class ActivateProjectTypeServiceTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name="Activate ProjectType Organization"
        )

        self.admin = User.objects.create_user(
            email="activateadmin@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        self.project_type = ProjectType.objects.create(
            organization=self.organization,
            name="Old Audit",
            is_active=False,
        )

    def test_admin_can_activate_project_type(self):
        updated = activate_project_type(
            project_type=self.project_type,
            actor=self.admin,
        )

        self.assertTrue(updated.is_active)
        self.assertEqual(updated.updated_by, self.admin)

    def test_project_manager_can_activate_project_type(self):
        manager = User.objects.create_user(
            email="activatemanager@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=manager,
            organization=self.organization,
            role=Membership.Role.PROJECT_MANAGER,
            status=Membership.Status.ACTIVE,
        )

        updated = activate_project_type(
            project_type=self.project_type,
            actor=manager,
        )

        self.assertTrue(updated.is_active)
        self.assertEqual(updated.updated_by, manager)

    def test_auditor_cannot_activate_project_type(self):
        auditor = User.objects.create_user(
            email="activateauditor@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=auditor,
            organization=self.organization,
            role=Membership.Role.AUDITOR,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            activate_project_type(
                project_type=self.project_type,
                actor=auditor,
            )

    def test_viewer_cannot_activate_project_type(self):
        viewer = User.objects.create_user(
            email="activateviewer@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=viewer,
            organization=self.organization,
            role=Membership.Role.VIEWER,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            activate_project_type(
                project_type=self.project_type,
                actor=viewer,
            )

    def test_non_member_cannot_activate_project_type(self):
        outsider = User.objects.create_user(
            email="activateoutsider@example.com",
            password="TestPassword123!",
        )

        with self.assertRaises(PermissionDenied):
            activate_project_type(
                project_type=self.project_type,
                actor=outsider,
            )

    def test_already_active_type_remains_active(self):
        self.project_type.is_active = True
        self.project_type.save(update_fields=["is_active"])

        original_updated_by = self.project_type.updated_by

        updated = activate_project_type(
            project_type=self.project_type,
            actor=self.admin,
        )

        self.assertTrue(updated.is_active)
        self.assertEqual(updated.updated_by, original_updated_by)

    def test_activation_does_not_change_project_type_name(self):
        updated = activate_project_type(
            project_type=self.project_type,
            actor=self.admin,
        )

        self.assertEqual(updated.name, "Old Audit")

    def test_other_organization_admin_cannot_activate_type(self):
        another_org = Organization.objects.create(
            name="Another Activate Organization"
        )

        another_admin = User.objects.create_user(
            email="anotheractivateadmin@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=another_admin,
            organization=another_org,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            activate_project_type(
                project_type=self.project_type,
                actor=another_admin,
            )


class DeactivateProjectTypeServiceTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name="Deactivate ProjectType Organization"
        )

        self.admin = User.objects.create_user(
            email="deactivateadmin@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        self.project_type = ProjectType.objects.create(
            organization=self.organization,
            name="Internal Audit",
            is_active=True,
        )

    def test_admin_can_deactivate_project_type(self):
        updated = deactivate_project_type(
            project_type=self.project_type,
            actor=self.admin,
        )

        self.assertFalse(updated.is_active)
        self.assertEqual(updated.updated_by, self.admin)

    def test_project_manager_can_deactivate_project_type(self):
        manager = User.objects.create_user(
            email="deactivatemanager@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=manager,
            organization=self.organization,
            role=Membership.Role.PROJECT_MANAGER,
            status=Membership.Status.ACTIVE,
        )

        updated = deactivate_project_type(
            project_type=self.project_type,
            actor=manager,
        )

        self.assertFalse(updated.is_active)
        self.assertEqual(updated.updated_by, manager)

    def test_auditor_cannot_deactivate_project_type(self):
        auditor = User.objects.create_user(
            email="deactivateauditor@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=auditor,
            organization=self.organization,
            role=Membership.Role.AUDITOR,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            deactivate_project_type(
                project_type=self.project_type,
                actor=auditor,
            )

    def test_viewer_cannot_deactivate_project_type(self):
        viewer = User.objects.create_user(
            email="deactivateviewer@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=viewer,
            organization=self.organization,
            role=Membership.Role.VIEWER,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            deactivate_project_type(
                project_type=self.project_type,
                actor=viewer,
            )

    def test_non_member_cannot_deactivate_project_type(self):
        outsider = User.objects.create_user(
            email="deactivateoutsider@example.com",
            password="TestPassword123!",
        )

        with self.assertRaises(PermissionDenied):
            deactivate_project_type(
                project_type=self.project_type,
                actor=outsider,
            )

    def test_already_inactive_type_remains_inactive(self):
        self.project_type.is_active = False
        self.project_type.save(update_fields=["is_active"])

        original_updated_by = self.project_type.updated_by

        updated = deactivate_project_type(
            project_type=self.project_type,
            actor=self.admin,
        )

        self.assertFalse(updated.is_active)
        self.assertEqual(updated.updated_by, original_updated_by)

    def test_deactivation_does_not_change_project_type_name(self):
        updated = deactivate_project_type(
            project_type=self.project_type,
            actor=self.admin,
        )

        self.assertEqual(updated.name, "Internal Audit")

    def test_other_organization_admin_cannot_deactivate_type(self):
        another_org = Organization.objects.create(
            name="Another Deactivate Organization"
        )

        another_admin = User.objects.create_user(
            email="anotherdeactivateadmin@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=another_admin,
            organization=another_org,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            deactivate_project_type(
                project_type=self.project_type,
                actor=another_admin,
            )

class RatingScaleValidatorTests(TestCase):

    def setUp(self):
        self.rating_scale = copy.deepcopy(DEFAULT_RATING_SCALE)

    def test_accepts_default_rating_scale(self):
        validate_rating_scale(self.rating_scale)

    def test_accepts_custom_labels_and_colors(self):
        self.rating_scale[0]["label"] = "Minor"
        self.rating_scale[0]["color_class"] = "custom-green"

        validate_rating_scale(self.rating_scale)

    def test_rejects_non_list_rating_scale(self):
        with self.assertRaises(ValidationError):
            validate_rating_scale({})

    def test_rejects_incorrect_number_of_levels(self):
        with self.assertRaises(ValidationError):
            validate_rating_scale(self.rating_scale[:3])

    def test_rejects_wrong_rating_key(self):
        self.rating_scale[0]["key"] = "minor"

        with self.assertRaises(ValidationError):
            validate_rating_scale(self.rating_scale)

    def test_rejects_incorrect_minimum_score(self):
        self.rating_scale[0]["min_score"] = 2

        with self.assertRaises(ValidationError):
            validate_rating_scale(self.rating_scale)

    def test_rejects_incorrect_maximum_score(self):
        self.rating_scale[0]["max_score"] = 5

        with self.assertRaises(ValidationError):
            validate_rating_scale(self.rating_scale)

    def test_rejects_empty_label(self):
        self.rating_scale[0]["label"] = " "

        with self.assertRaises(ValidationError):
            validate_rating_scale(self.rating_scale)

    def test_rejects_empty_color_class(self):
        self.rating_scale[0]["color_class"] = ""

        with self.assertRaises(ValidationError):
            validate_rating_scale(self.rating_scale)

    def test_rejects_non_dictionary_level(self):
        self.rating_scale[0] = "low"

        with self.assertRaises(ValidationError):
            validate_rating_scale(self.rating_scale)

    def test_rejects_boolean_minimum_score(self):
        self.rating_scale[0]["min_score"] = True

        with self.assertRaises(ValidationError):
            validate_rating_scale(self.rating_scale)


class LabelsValidatorTests(TestCase):

    def setUp(self):
        self.labels = {
            "project": "Engagement",
            "objective": "Objective",
            "risk": "Risk",
            "control": "Control",
            "control_test": "Control Test",
            "issue": "Finding",
            "action": "Remediation",
        }

    def test_accepts_valid_labels(self):
        validate_labels(self.labels)

    def test_accepts_custom_label_values(self):
        self.labels["risk"] = "Business Risk"
        self.labels["issue"] = "Audit Finding"

        validate_labels(self.labels)

    def test_rejects_non_dictionary_labels(self):
        with self.assertRaises(ValidationError):
            validate_labels(["project", "risk"])

    def test_rejects_missing_required_keys(self):
        self.labels.pop("issue")

        with self.assertRaises(ValidationError):
            validate_labels(self.labels)

    def test_rejects_empty_label(self):
        self.labels["risk"] = ""

        with self.assertRaises(ValidationError):
            validate_labels(self.labels)

    def test_rejects_whitespace_only_label(self):
        self.labels["risk"] = "   "

        with self.assertRaises(ValidationError):
            validate_labels(self.labels)

    def test_rejects_non_string_label(self):
        self.labels["risk"] = 123

        with self.assertRaises(ValidationError):
            validate_labels(self.labels)


class TestingRoundsValidatorTests(TestCase):

    def setUp(self):
        self.rounds = [
            {"key": "round_1", "name": "Initial Testing"},
            {"key": "round_2", "name": "Follow-up Testing"},
        ]

    def test_accepts_valid_rounds(self):
        validate_rounds(self.rounds)

    def test_accepts_one_round(self):
        validate_rounds([
            {"key": "round_1", "name": "Initial Testing"}
        ])

    def test_accepts_four_rounds(self):
        validate_rounds([
            {"key": "round_1", "name": "Initial"},
            {"key": "round_2", "name": "Follow-up 1"},
            {"key": "round_3", "name": "Follow-up 2"},
            {"key": "round_4", "name": "Final"},
        ])

    def test_rejects_non_list_rounds(self):
        with self.assertRaises(ValidationError):
            validate_rounds({})

    def test_rejects_empty_rounds(self):
        with self.assertRaises(ValidationError):
            validate_rounds([])

    def test_rejects_more_than_four_rounds(self):
        rounds = [
            {"key": f"round_{i}", "name": f"Round {i}"}
            for i in range(1, 6)
        ]

        with self.assertRaises(ValidationError):
            validate_rounds(rounds)

    def test_rejects_non_dictionary_round(self):
        with self.assertRaises(ValidationError):
            validate_rounds(["Initial Testing"])

    def test_rejects_wrong_round_key(self):
        self.rounds[1]["key"] = "round_3"

        with self.assertRaises(ValidationError):
            validate_rounds(self.rounds)

    def test_rejects_empty_round_name(self):
        self.rounds[0]["name"] = ""

        with self.assertRaises(ValidationError):
            validate_rounds(self.rounds)

    def test_rejects_duplicate_round_names(self):
        self.rounds[1]["name"] = "Initial Testing"

        with self.assertRaises(ValidationError):
            validate_rounds(self.rounds)

    def test_rejects_case_insensitive_duplicate_names(self):
        self.rounds[1]["name"] = "initial testing"

        with self.assertRaises(ValidationError):
            validate_rounds(self.rounds)

class CustomFieldsValidatorTests(TestCase):

    def test_accepts_empty_custom_fields(self):
        self.assertIsNone(validate_custom_fields([]))

    def test_accepts_valid_text_field(self):
        custom_fields = [
            {
                "name": "department",
                "label": "Department",
                "type": "text",
                "required": True,
                "default": "Finance",
                "validation_rules": {},
                "display_order": 1,
            }
        ]
        self.assertIsNone(validate_custom_fields(custom_fields))

    def test_accepts_valid_number_field(self):
        custom_fields = [
            {
                "name": "employee_count",
                "label": "Employee Count",
                "type": "number",
                "required": False,
                "default": 100,
                "validation_rules": {},
                "display_order": 1,
            }
        ]
        self.assertIsNone(validate_custom_fields(custom_fields))

    def test_accepts_valid_date_field(self):
        custom_fields = [
            {
                "name": "review_date",
                "label": "Review Date",
                "type": "date",
                "required": True,
                "default": "2026-12-26",
                "validation_rules": {},
                "display_order": 1,
            }
        ]
        self.assertIsNone(validate_custom_fields(custom_fields))

    def test_accepts_valid_choice_field(self):
        custom_fields = [
            {
                "name": "department",
                "label": "Department",
                "type": "choice",
                "required": True,
                "default": "Finance",
                "validation_rules": {
                    "options": ["Finance", "IT", "HR"]
                },
                "display_order": 1,
            }
        ]
        self.assertIsNone(validate_custom_fields(custom_fields))

    def test_accepts_five_custom_fields(self):
        custom_fields = [
            {
                "name": f"field_{i}",
                "label": f"Field {i}",
                "type": "text",
                "required": False,
                "default": None,
                "validation_rules": {},
                "display_order": i,
            }
            for i in range(1, 6)
        ]
        self.assertIsNone(validate_custom_fields(custom_fields))

    def test_rejects_non_list(self):
        with self.assertRaises(ValidationError):
            validate_custom_fields({})

    def test_rejects_more_than_five_fields(self):
        custom_fields = [
            {
                "name": f"field_{i}",
                "label": f"Field {i}",
                "type": "text",
                "required": False,
                "default": None,
                "validation_rules": {},
                "display_order": i,
            }
            for i in range(1, 7)
        ]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)

    def test_rejects_non_dictionary_field(self):
        with self.assertRaises(ValidationError):
            validate_custom_fields(["invalid"])

    def test_rejects_empty_name(self):
        custom_fields = [{
            "name": " ",
            "label": "Department",
            "type": "text",
            "required": True,
            "default": None,
            "validation_rules": {},
            "display_order": 1,
        }]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)

    def test_rejects_duplicate_names_case_insensitively(self):
        custom_fields = [
            {
                "name": "department",
                "label": "Department",
                "type": "text",
                "required": False,
                "default": None,
                "validation_rules": {},
                "display_order": 1,
            },
            {
                "name": "DEPARTMENT",
                "label": "Other Department",
                "type": "text",
                "required": False,
                "default": None,
                "validation_rules": {},
                "display_order": 2,
            },
        ]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)

    def test_rejects_empty_label(self):
        custom_fields = [{
            "name": "department",
            "label": " ",
            "type": "text",
            "required": True,
            "default": None,
            "validation_rules": {},
            "display_order": 1,
        }]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)

    def test_rejects_unsupported_field_type(self):
        custom_fields = [{
            "name": "department",
            "label": "Department",
            "type": "file",
            "required": True,
            "default": None,
            "validation_rules": {},
            "display_order": 1,
        }]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)

    def test_rejects_non_boolean_required(self):
        custom_fields = [{
            "name": "department",
            "label": "Department",
            "type": "text",
            "required": "yes",
            "default": None,
            "validation_rules": {},
            "display_order": 1,
        }]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)

    def test_rejects_invalid_display_order(self):
        custom_fields = [{
            "name": "department",
            "label": "Department",
            "type": "text",
            "required": True,
            "default": None,
            "validation_rules": {},
            "display_order": 0,
        }]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)

    def test_rejects_non_dictionary_validation_rules(self):
        custom_fields = [{
            "name": "department",
            "label": "Department",
            "type": "text",
            "required": True,
            "default": None,
            "validation_rules": [],
            "display_order": 1,
        }]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)

    def test_rejects_invalid_text_default(self):
        custom_fields = [{
            "name": "department",
            "label": "Department",
            "type": "text",
            "required": True,
            "default": 123,
            "validation_rules": {},
            "display_order": 1,
        }]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)

    def test_rejects_invalid_number_default(self):
        custom_fields = [{
            "name": "employee_count",
            "label": "Employee Count",
            "type": "number",
            "required": True,
            "default": "100",
            "validation_rules": {},
            "display_order": 1,
        }]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)

    def test_rejects_invalid_date_default(self):
        custom_fields = [{
            "name": "review_date",
            "label": "Review Date",
            "type": "date",
            "required": True,
            "default": "not-a-date",
            "validation_rules": {},
            "display_order": 1,
        }]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)

    def test_rejects_choice_without_options(self):
        custom_fields = [{
            "name": "department",
            "label": "Department",
            "type": "choice",
            "required": True,
            "default": None,
            "validation_rules": {},
            "display_order": 1,
        }]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)

    def test_rejects_duplicate_choice_options(self):
        custom_fields = [{
            "name": "department",
            "label": "Department",
            "type": "choice",
            "required": True,
            "default": None,
            "validation_rules": {
                "options": ["Finance", "finance"]
            },
            "display_order": 1,
        }]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)

    def test_rejects_choice_default_not_in_options(self):
        custom_fields = [{
            "name": "department",
            "label": "Department",
            "type": "choice",
            "required": True,
            "default": "Legal",
            "validation_rules": {
                "options": ["Finance", "IT", "HR"]
            },
            "display_order": 1,
        }]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)

    def test_rejects_options_for_non_choice_field(self):
        custom_fields = [{
            "name": "department",
            "label": "Department",
            "type": "text",
            "required": True,
            "default": None,
            "validation_rules": {
                "options": ["Finance", "IT"]
            },
            "display_order": 1,
        }]
        with self.assertRaises(ValidationError):
            validate_custom_fields(custom_fields)


class ArchiveRestoreProjectTypeServiceTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name="Archive Restore Organization"
        )

        self.admin = User.objects.create_user(
            email="archivetestadmin@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        self.project_type = ProjectType.objects.create(
            organization=self.organization,
            name="Internal Audit",
            is_active=True,
        )

    def test_admin_can_archive_project_type(self):
        archived = archive_project_type(
            project_type=self.project_type,
            actor=self.admin,
        )

        self.assertTrue(archived.is_archived)
        self.assertIsNotNone(archived.archived_at)
        self.assertEqual(archived.archived_by, self.admin)
        self.assertEqual(archived.updated_by, self.admin)

    def test_project_manager_can_archive_project_type(self):
        manager = User.objects.create_user(
            email="archivepm@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=manager,
            organization=self.organization,
            role=Membership.Role.PROJECT_MANAGER,
            status=Membership.Status.ACTIVE,
        )

        archived = archive_project_type(
            project_type=self.project_type,
            actor=manager,
        )

        self.assertTrue(archived.is_archived)
        self.assertEqual(archived.archived_by, manager)

    def test_auditor_cannot_archive_project_type(self):
        auditor = User.objects.create_user(
            email="archiveauditor@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=auditor,
            organization=self.organization,
            role=Membership.Role.AUDITOR,
            status=Membership.Status.ACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            archive_project_type(
                project_type=self.project_type,
                actor=auditor,
            )

    def test_non_member_cannot_archive_project_type(self):
        outsider = User.objects.create_user(
            email="archiveoutsider@example.com",
            password="TestPassword123!",
        )

        with self.assertRaises(PermissionDenied):
            archive_project_type(
                project_type=self.project_type,
                actor=outsider,
            )

    def test_archiving_already_archived_type_is_safe(self):
        first = archive_project_type(
            project_type=self.project_type,
            actor=self.admin,
        )
        original_archived_at = first.archived_at

        second = archive_project_type(
            project_type=self.project_type,
            actor=self.admin,
        )

        self.assertTrue(second.is_archived)
        self.assertEqual(second.archived_at, original_archived_at)

    def test_admin_can_restore_project_type(self):
        archive_project_type(
            project_type=self.project_type,
            actor=self.admin,
        )

        restored = restore_project_type(
            project_type=self.project_type,
            actor=self.admin,
        )

        self.assertFalse(restored.is_archived)
        self.assertIsNone(restored.archived_at)
        self.assertIsNone(restored.archived_by)
        self.assertEqual(restored.updated_by, self.admin)

    def test_restore_preserves_inactive_state(self):
        self.project_type.is_active = False
        self.project_type.save(update_fields=["is_active"])

        archive_project_type(
            project_type=self.project_type,
            actor=self.admin,
        )

        restored = restore_project_type(
            project_type=self.project_type,
            actor=self.admin,
        )

        self.assertFalse(restored.is_archived)
        self.assertFalse(restored.is_active)

    def test_viewer_cannot_restore_project_type(self):
        viewer = User.objects.create_user(
            email="restoreviewer@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=viewer,
            organization=self.organization,
            role=Membership.Role.VIEWER,
            status=Membership.Status.ACTIVE,
        )

        archive_project_type(
            project_type=self.project_type,
            actor=self.admin,
        )

        with self.assertRaises(PermissionDenied):
            restore_project_type(
                project_type=self.project_type,
                actor=viewer,
            )

class ProjectLifecycleServiceTests(TestCase):

    def setUp(self):
        self.organization = Organization.objects.create(
            name="Lifecycle Test Organization"
        )

        self.admin = User.objects.create_user(
            email="lifecycle_admin@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        self.project_type = ProjectType.objects.create(
            organization=self.organization,
            name="Lifecycle Audit",
        )

        self.project = Project.objects.create(
            organization=self.organization,
            project_type=self.project_type,
            name="Lifecycle Test Project",
        )

    def test_planning_to_fieldwork_is_allowed(self):
        """A project can move from Planning to Fieldwork."""

        project = change_project_status(
            project=self.project,
            actor=self.admin,
            new_status=Project.Status.FIELDWORK,
        )

        self.assertEqual(
            project.status,
            Project.Status.FIELDWORK,
        )

    def test_successful_transition_creates_history(self):
        """A successful transition must create an audit record."""

        change_project_status(
            project=self.project,
            actor=self.admin,
            new_status=Project.Status.FIELDWORK,
        )

        history = ProjectStatusHistory.objects.get(
            project=self.project
        )

        self.assertEqual(
            history.from_status,
            Project.Status.PLANNING,
        )

        self.assertEqual(
            history.to_status,
            Project.Status.FIELDWORK,
        )

        self.assertEqual(history.changed_by, self.admin)

        self.assertEqual(
            history.event_type,
            ProjectStatusHistory.EventType.STATUS_CHANGED,
        )

    def test_direct_forward_transition_is_rejected(self):
        """Planning cannot jump directly to Reporting."""

        with self.assertRaises(ValidationError):
            change_project_status(
                project=self.project,
                actor=self.admin,
                new_status=Project.Status.REPORTING,
            )

        self.assertFalse(
            ProjectStatusHistory.objects.filter(
                project=self.project
            ).exists()
        )

    def test_backward_transition_requires_reason(self):
        """Moving backward without a reason must fail."""

        self.project.status = Project.Status.FIELDWORK
        self.project.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            change_project_status(
                project=self.project,
                actor=self.admin,
                new_status=Project.Status.PLANNING,
            )

        self.assertFalse(
            ProjectStatusHistory.objects.filter(
                project=self.project
            ).exists()
        )

    def test_backward_transition_with_reason_is_allowed(self):
        """A backward transition with a reason is allowed."""

        self.project.status = Project.Status.FIELDWORK
        self.project.save(update_fields=["status"])

        project = change_project_status(
            project=self.project,
            actor=self.admin,
            new_status=Project.Status.PLANNING,
            reason="Additional fieldwork is required.",
        )

        self.assertEqual(
            project.status,
            Project.Status.PLANNING,
        )

        history = ProjectStatusHistory.objects.get(
            project=self.project,
        )

        self.assertEqual(
            history.event_type,
            ProjectStatusHistory.EventType.STATUS_CHANGED,
        )
        self.assertEqual(
            history.from_status,
            Project.Status.FIELDWORK,
        )
        self.assertEqual(
            history.to_status,
            Project.Status.PLANNING,
        )
        self.assertEqual(
            history.reason,
            "Additional fieldwork is required.",
        )
        self.assertEqual(history.changed_by, self.admin)

    def test_closed_transition_is_blocked(self):
        """Closing remains blocked until close validations exist."""

        self.project.status = Project.Status.REPORTING
        self.project.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            change_project_status(
                project=self.project,
                actor=self.admin,
                new_status=Project.Status.CLOSED,
            )

    def test_unauthorized_user_cannot_change_status(self):
        """A non-member cannot change project status."""

        outsider = User.objects.create_user(
            email="lifecycle_outsider@example.com",
            password="TestPassword123!",
        )

        with self.assertRaises(PermissionDenied):
            change_project_status(
                project=self.project,
                actor=outsider,
                new_status=Project.Status.FIELDWORK,
            )

    def test_paused_project_cannot_change_status(self):
        self.project.is_paused = True
        self.project.save(update_fields=["is_paused"])

        with self.assertRaises(ValidationError):
            change_project_status(
                project=self.project,
                actor=self.admin,
                new_status=Project.Status.FIELDWORK,
            )

    def test_cancelled_project_cannot_change_status(self):
        self.project.is_cancelled = True
        self.project.save(update_fields=["is_cancelled"])

        with self.assertRaises(ValidationError):
            change_project_status(
                project=self.project,
                actor=self.admin,
                new_status=Project.Status.FIELDWORK,
            )

    def test_archived_project_cannot_change_status(self):
        self.project.is_archived = True
        self.project.save(update_fields=["is_archived"])

        with self.assertRaises(ValidationError):
            change_project_status(
                project=self.project,
                actor=self.admin,
                new_status=Project.Status.FIELDWORK,
            )

    def test_deleted_project_cannot_change_status(self):
        self.project.is_deleted = True
        self.project.save(update_fields=["is_deleted"])

        with self.assertRaises(ValidationError):
            change_project_status(
                project=self.project,
                actor=self.admin,
                new_status=Project.Status.FIELDWORK,
            )

    def test_pause_project_successfully(self):
        project = pause_project(
            project=self.project,
            actor=self.admin,
        )

        self.assertTrue(project.is_paused)
        self.assertEqual(project.status, Project.Status.PLANNING)

    def test_pause_project_creates_history(self):
        pause_project(
            project=self.project,
            actor=self.admin,
        )

        history = ProjectStatusHistory.objects.get(
            project=self.project,
            event_type=ProjectStatusHistory.EventType.PAUSED,
        )

        self.assertEqual(history.from_status, Project.Status.PLANNING)
        self.assertEqual(history.to_status, Project.Status.PLANNING)
        self.assertEqual(history.changed_by, self.admin)

    def test_resume_project_successfully(self):
        self.project.is_paused = True
        self.project.save(update_fields=["is_paused"])

        project = resume_project(
            project=self.project,
            actor=self.admin,
        )

        self.assertFalse(project.is_paused)
        self.assertEqual(project.status, Project.Status.PLANNING)

    def test_resume_project_creates_history(self):
        self.project.is_paused = True
        self.project.save(update_fields=["is_paused"])

        resume_project(
            project=self.project,
            actor=self.admin,
        )

        history = ProjectStatusHistory.objects.get(
            project=self.project,
            event_type=ProjectStatusHistory.EventType.RESUMED,
        )

        self.assertEqual(history.from_status, Project.Status.PLANNING)
        self.assertEqual(history.to_status, Project.Status.PLANNING)
        self.assertEqual(history.changed_by, self.admin)

    def test_already_paused_project_cannot_be_paused_again(self):
        self.project.is_paused = True
        self.project.save(update_fields=["is_paused"])

        with self.assertRaises(ValidationError):
            pause_project(
                project=self.project,
                actor=self.admin,
            )

    def test_unpaused_project_cannot_be_resumed(self):
        with self.assertRaises(ValidationError):
            resume_project(
                project=self.project,
                actor=self.admin,
            )

    def test_closed_project_cannot_be_paused(self):
        self.project.status = Project.Status.CLOSED
        self.project.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            pause_project(
                project=self.project,
                actor=self.admin,
            )

    def test_unauthorized_user_cannot_pause_project(self):
        outsider = User.objects.create_user(
            email="lifecycle_outsider@example.com",
            password="TestPassword123!",
        )

        with self.assertRaises(PermissionDenied):
            pause_project(
                project=self.project,
                actor=outsider,
            )

    def test_cancel_project_successfully(self):
        project = cancel_project(
            project=self.project,
            actor=self.admin,
            reason="Project funding was withdrawn.",
        )

        self.assertTrue(project.is_cancelled)
        self.assertEqual(project.status, Project.Status.PLANNING)

    def test_cancel_project_creates_history(self):
        cancel_project(
            project=self.project,
            actor=self.admin,
            reason="Project scope changed.",
        )

        history = ProjectStatusHistory.objects.get(
            project=self.project,
            event_type=ProjectStatusHistory.EventType.CANCELLED,
        )

        self.assertEqual(history.reason, "Project scope changed.")
        self.assertEqual(history.from_status, Project.Status.PLANNING)
        self.assertEqual(history.to_status, Project.Status.PLANNING)
        self.assertEqual(history.changed_by, self.admin)

    def test_cancel_project_requires_reason(self):
        with self.assertRaises(ValidationError):
            cancel_project(
                project=self.project,
                actor=self.admin,
                reason="   ",
            )

    def test_already_cancelled_project_cannot_be_cancelled_again(self):
        self.project.is_cancelled = True
        self.project.save(update_fields=["is_cancelled"])

        with self.assertRaises(ValidationError):
            cancel_project(
                project=self.project,
                actor=self.admin,
                reason="Trying again.",
            )

    def test_paused_project_cannot_be_cancelled(self):
        self.project.is_paused = True
        self.project.save(update_fields=["is_paused"])

        with self.assertRaises(ValidationError):
            cancel_project(
                project=self.project,
                actor=self.admin,
                reason="Project stopped.",
            )

    def test_closed_project_cannot_be_cancelled(self):
        self.project.status = Project.Status.CLOSED
        self.project.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            cancel_project(
                project=self.project,
                actor=self.admin,
                reason="Project stopped.",
            )

    def test_unauthorized_user_cannot_cancel_project(self):
        outsider = User.objects.create_user(
            email="cancel_outsider@example.com",
            password="TestPassword123!",
        )

        with self.assertRaises(PermissionDenied):
            cancel_project(
                project=self.project,
                actor=outsider,
                reason="Unauthorized cancellation.",
            )

    def test_reopen_closed_project_successfully(self):
        self.project.status = Project.Status.CLOSED
        self.project.save(update_fields=["status"])

        project = reopen_project(
            project=self.project,
            actor=self.admin,
            reason="Management approved reopening.",
        )

        self.assertEqual(project.status, Project.Status.REPORTING)

    def test_reopen_creates_audit_history(self):
        self.project.status = Project.Status.CLOSED
        self.project.save(update_fields=["status"])

        reopen_project(
            project=self.project,
            actor=self.admin,
            reason="Additional audit work is required.",
        )

        history = ProjectStatusHistory.objects.get(
            project=self.project,
            event_type=ProjectStatusHistory.EventType.REOPENED,
        )

        self.assertEqual(history.from_status, Project.Status.CLOSED)
        self.assertEqual(history.to_status, Project.Status.REPORTING)
        self.assertEqual(
            history.reason,
            "Additional audit work is required.",
        )
        self.assertEqual(history.changed_by, self.admin)

    def test_reopen_requires_reason(self):
        self.project.status = Project.Status.CLOSED
        self.project.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            reopen_project(
                project=self.project,
                actor=self.admin,
                reason="   ",
            )

    def test_non_closed_project_cannot_be_reopened(self):
        with self.assertRaises(ValidationError):
            reopen_project(
                project=self.project,
                actor=self.admin,
                reason="Trying to reopen.",
            )

    def test_archived_project_cannot_be_reopened(self):
        self.project.status = Project.Status.CLOSED
        self.project.is_archived = True
        self.project.save(update_fields=["status", "is_archived"])

        with self.assertRaises(ValidationError):
            reopen_project(
                project=self.project,
                actor=self.admin,
                reason="Reopening audit.",
            )

    def test_cancelled_project_cannot_be_reopened(self):
        self.project.status = Project.Status.CLOSED
        self.project.is_cancelled = True
        self.project.save(update_fields=["status", "is_cancelled"])

        with self.assertRaises(ValidationError):
            reopen_project(
                project=self.project,
                actor=self.admin,
                reason="Reopening audit.",
            )

    def test_closed_project_cannot_use_normal_status_change(self):
        self.project.status = Project.Status.CLOSED
        self.project.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            change_project_status(
                project=self.project,
                actor=self.admin,
                new_status=Project.Status.REPORTING,
                reason="Trying normal transition.",
            )

    def test_inactive_member_cannot_change_project_status(self):
        inactive_user = User.objects.create_user(
            email="inactive_lifecycle@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=inactive_user,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.INACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            change_project_status(
                project=self.project,
                actor=inactive_user,
                new_status=Project.Status.FIELDWORK,
            )

        self.assertEqual(
            self.project.status,
            Project.Status.PLANNING,
        )

        self.assertFalse(
            ProjectStatusHistory.objects.filter(
                project=self.project
            ).exists()
        )

    def test_leaver_member_cannot_change_project_status(self):
        leaver_user = User.objects.create_user(
            email="leaver_lifecycle@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=leaver_user,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.LEAVER,
        )

        with self.assertRaises(PermissionDenied):
            change_project_status(
                project=self.project,
                actor=leaver_user,
                new_status=Project.Status.FIELDWORK,
            )

        self.assertEqual(
            self.project.status,
            Project.Status.PLANNING,
        )

        self.assertFalse(
            ProjectStatusHistory.objects.filter(
                project=self.project
            ).exists()
        )

    def test_inactive_member_cannot_pause_project(self):
        inactive_user = User.objects.create_user(
            email="inactive_pause@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=inactive_user,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.INACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            pause_project(
                project=self.project,
                actor=inactive_user,
            )

        self.assertFalse(self.project.is_paused)
        self.assertFalse(
            ProjectStatusHistory.objects.filter(
                project=self.project
            ).exists()
        )

    def test_inactive_member_cannot_resume_project(self):
        self.project.is_paused = True
        self.project.save(update_fields=["is_paused"])

        inactive_user = User.objects.create_user(
            email="inactive_resume@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=inactive_user,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.INACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            resume_project(
                project=self.project,
                actor=inactive_user,
            )

        self.assertTrue(self.project.is_paused)

        self.assertFalse(
            ProjectStatusHistory.objects.filter(
                project=self.project
            ).exists()
        )

    def test_inactive_member_cannot_cancel_project(self):
        inactive_user = User.objects.create_user(
            email="inactive_cancel@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=inactive_user,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.INACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            cancel_project(
                project=self.project,
                actor=inactive_user,
                reason="Testing inactive membership.",
            )

        self.assertFalse(self.project.is_cancelled)

        self.assertFalse(
            ProjectStatusHistory.objects.filter(
                project=self.project
            ).exists()
        )

    def test_inactive_member_cannot_reopen_project(self):
        self.project.status = Project.Status.CLOSED
        self.project.save(update_fields=["status"])

        inactive_user = User.objects.create_user(
            email="inactive_reopen@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=inactive_user,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.INACTIVE,
        )

        with self.assertRaises(PermissionDenied):
            reopen_project(
                project=self.project,
                actor=inactive_user,
                reason="Testing inactive membership.",
            )

        self.assertEqual(
            self.project.status,
            Project.Status.CLOSED,
        )

        self.assertFalse(
            ProjectStatusHistory.objects.filter(
                project=self.project
            ).exists()
        )

    def test_invalid_existing_status_is_rejected(self):
        self.project.status = "LEGACY_STATUS"
        self.project.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            change_project_status(
                project=self.project,
                actor=self.admin,
                new_status=Project.Status.FIELDWORK,
            )

        self.assertFalse(
            ProjectStatusHistory.objects.filter(
                project=self.project
            ).exists()
        )