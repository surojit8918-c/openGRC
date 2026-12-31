
from rest_framework.test import APITestCase
from django.urls import reverse

from accounts.models import Membership, Organization, User
from projects.models import (
    Project,
    ProjectType,
    ProjectStatusHistory,
    ProjectMembership,
)

class ProjectStatusHistoryAPITests(APITestCase):

    def setUp(self):
        self.organization = Organization.objects.create(
            name="History Test Organization"
        )

        self.admin = User.objects.create_user(
            email="history_admin@example.com",
            password="TestPassword123!",
        )

        self.membership = Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        self.project_type = ProjectType.objects.create(
            organization=self.organization,
            name="History Audit",
        )

        self.project = Project.objects.create(
            organization=self.organization,
            project_type=self.project_type,
            name="History Test Project",
        )

        self.url = reverse(
            "project-status-history",
            kwargs={"project_id": self.project.id},
        )

        self.history = ProjectStatusHistory.objects.create(
            project=self.project,
            event_type=ProjectStatusHistory.EventType.STATUS_CHANGED,
            from_status=Project.Status.PLANNING,
            to_status=Project.Status.FIELDWORK,
            reason="Started fieldwork",
            changed_by=self.admin,
        )

    def test_active_admin_can_view_project_history(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "success")
        self.assertEqual(len(response.data["results"]), 1)

        history = response.data["results"][0]

        self.assertEqual(history["event_type"], "STATUS_CHANGED")
        self.assertEqual(history["from_status"], "PLANNING")
        self.assertEqual(history["to_status"], "FIELDWORK")
        self.assertEqual(history["reason"], "Started fieldwork")

    def test_all_active_organization_roles_can_view_history(self):
        allowed_roles = [
            Membership.Role.ADMIN,
            Membership.Role.PROJECT_MANAGER,
            Membership.Role.AUDITOR,
            Membership.Role.VIEWER,
            Membership.Role.BUSINESS_USER,
        ]

        for role in allowed_roles:
            with self.subTest(role=role):
                self.membership.role = role
                self.membership.status = Membership.Status.ACTIVE
                self.membership.save()

                self.client.force_authenticate(user=self.admin)

                response = self.client.get(self.url)

                self.assertEqual(response.status_code, 200)

    def test_inactive_member_cannot_view_history(self):
        self.membership.status = Membership.Status.INACTIVE
        self.membership.save()

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

    def test_leaver_cannot_view_history(self):
        self.membership.status = Membership.Status.LEAVER
        self.membership.save()

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

    def test_anonymous_user_cannot_view_history(self):
        response = self.client.get(self.url)

        self.assertIn(response.status_code, [401, 403])

    def test_other_organization_member_cannot_view_history(self):
        another_org = Organization.objects.create(
            name="Another Organization"
        )

        another_user = User.objects.create_user(
            email="outsider@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=another_user,
            organization=another_org,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        self.client.force_authenticate(user=another_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 404)


    def test_empty_history_returns_empty_results(self):
        self.history.delete()

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"], [])

    def test_history_is_returned_newest_first(self):
        newer_history = ProjectStatusHistory.objects.create(
            project=self.project,
            event_type=ProjectStatusHistory.EventType.PAUSED,
            from_status=Project.Status.PLANNING,
            to_status=Project.Status.PLANNING,
            reason="Project paused",
            changed_by=self.admin,
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        returned_ids = [
            item["id"] for item in response.data["results"]
        ]

        self.assertEqual(
            returned_ids,
            [str(newer_history.id), str(self.history.id)],
        )

class ProjectDetailsAPITests(APITestCase):

    def setUp(self):
        self.organization = Organization.objects.create(
            name="Project Details Organization"
        )

        self.admin = User.objects.create_user(
            email="details_admin@example.com",
            password="TestPassword123!",
        )

        self.membership = Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        self.project_type = ProjectType.objects.create(
            organization=self.organization,
            name="Internal Audit",
        )

        self.project = Project.objects.create(
            organization=self.organization,
            project_type=self.project_type,
            name="Details Test Project",
            description="Testing project details API",
            created_by=self.admin,
        )

        self.url = reverse(
            "project-details",
            kwargs={"project_id": self.project.id},
        )

    def test_active_admin_can_view_project_details(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "success")
        self.assertEqual(
            response.data["data"]["name"],
            "Details Test Project",
        )

    def test_all_active_organization_roles_can_view_project(self):
        allowed_roles = [
            Membership.Role.ADMIN,
            Membership.Role.PROJECT_MANAGER,
            Membership.Role.AUDITOR,
            Membership.Role.VIEWER,
            Membership.Role.BUSINESS_USER,
        ]

        for role in allowed_roles:
            with self.subTest(role=role):
                self.membership.role = role
                self.membership.status = Membership.Status.ACTIVE
                self.membership.save()

                self.client.force_authenticate(user=self.admin)

                response = self.client.get(self.url)

                self.assertEqual(response.status_code, 200)

    def test_unassigned_active_member_can_view_project(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

    def test_inactive_member_cannot_view_project(self):
        self.membership.status = Membership.Status.INACTIVE
        self.membership.save()

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

    def test_leaver_cannot_view_project(self):
        self.membership.status = Membership.Status.LEAVER
        self.membership.save()

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

    def test_anonymous_user_cannot_view_project(self):
        response = self.client.get(self.url)

        self.assertIn(response.status_code, [401, 403])

    def test_other_organization_member_cannot_view_project(self):
        another_org = Organization.objects.create(
            name="Another Details Organization"
        )

        another_user = User.objects.create_user(
            email="details_outsider@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=another_user,
            organization=another_org,
            role=Membership.Role.ADMIN,
            status=Membership.Status.ACTIVE,
        )

        self.client.force_authenticate(user=another_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 404)

    def test_nonexistent_project_returns_404(self):
        import uuid

        self.client.force_authenticate(user=self.admin)

        url = reverse(
            "project-details",
            kwargs={"project_id": uuid.uuid4()},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)

    def test_admin_can_view_archived_project(self):
        self.project.is_archived = True
        self.project.save()

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

    def test_project_manager_can_view_archived_project(self):
        self.project.is_archived = True
        self.project.save()

        self.membership.role = Membership.Role.PROJECT_MANAGER
        self.membership.save()

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

    def test_other_active_roles_cannot_view_archived_project(self):
        self.project.is_archived = True
        self.project.save()

        restricted_roles = [
            Membership.Role.AUDITOR,
            Membership.Role.VIEWER,
            Membership.Role.BUSINESS_USER,
        ]

        for role in restricted_roles:
            with self.subTest(role=role):
                self.membership.role = role
                self.membership.status = Membership.Status.ACTIVE
                self.membership.save()

                self.client.force_authenticate(user=self.admin)

                response = self.client.get(self.url)

                self.assertEqual(response.status_code, 404)

    def test_deleted_project_returns_404(self):
        self.project.is_deleted = True
        self.project.save()

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 404)

    def test_project_organization_and_type_are_returned(self):
        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        data = response.data["data"]

        self.assertEqual(
            data["organization"]["id"],
            str(self.organization.id),
        )
        self.assertEqual(
            data["organization"]["name"],
            self.organization.name,
        )
        self.assertEqual(
            data["project_type"]["id"],
            str(self.project_type.id),
        )
        self.assertEqual(
            data["project_type"]["name"],
            self.project_type.name,
        )

    def test_assigned_active_members_are_returned(self):
        assigned_user = User.objects.create_user(
            email="assigned_user@example.com",
            password="TestPassword123!",
            first_name="Assigned",
            last_name="User",
        )

        Membership.objects.create(
            user=assigned_user,
            organization=self.organization,
            role=Membership.Role.AUDITOR,
            status=Membership.Status.ACTIVE,
        )

        ProjectMembership.objects.create(
            project=self.project,
            user=assigned_user,
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        members = response.data["data"]["members"]

        self.assertEqual(len(members), 1)
        self.assertEqual(
            members[0]["email"],
            assigned_user.email,
        )

    def test_inactive_assigned_members_are_not_returned(self):
        inactive_user = User.objects.create_user(
            email="inactive_assigned@example.com",
            password="TestPassword123!",
        )

        Membership.objects.create(
            user=inactive_user,
            organization=self.organization,
            role=Membership.Role.AUDITOR,
            status=Membership.Status.INACTIVE,
        )

        ProjectMembership.objects.create(
            project=self.project,
            user=inactive_user,
        )

        self.client.force_authenticate(user=self.admin)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["data"]["members"], [])