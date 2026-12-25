
from django.db import IntegrityError, transaction



from projects.models import Project, ProjectMembership, ProjectType


from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from accounts.models import Membership, Organization, User




from django.core.exceptions import PermissionDenied, ValidationError


from projects.services import (
    create_project,
    assign_user_to_project,
    remove_user_from_project,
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
