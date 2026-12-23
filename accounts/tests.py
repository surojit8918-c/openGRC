from django.test import TestCase
from django.urls import reverse
from django.db import IntegrityError, transaction
from django.core.exceptions import PermissionDenied, ValidationError

from accounts.models import User, Organization, Membership, Invitation
from accounts.services import create_invitation, hash_invitation_token


class OrganizationPermissionTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="admin@example.com",
            password="testpass123"
        )

        self.organization = Organization.objects.create(
            name="Test Organization"
        )

        Membership.objects.create(
            user=self.user,
            organization=self.organization,
            role=Membership.Role.ADMIN
        )

        self.url = reverse(
            "accounts:organization_dashboard",
            args=[self.organization.id]
        )

    def test_member_can_access_organization(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

    def test_non_member_cannot_access_organization(self):
        non_member = User.objects.create_user(
            email="nonmember@example.com",
            password="testpass123"
        )

        self.client.force_login(non_member)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)

    def test_inactive_member_cannot_access_organization(self):
        self.user.memberships.update(
            status=Membership.Status.INACTIVE
        )

        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

    def test_leaver_cannot_access_organization(self):
        self.user.memberships.update(
            status=Membership.Status.LEAVER
        )

        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

class EmailLoginTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            email="login@example.com",
            password="testpass123"
        )

        self.login_url = reverse("accounts:login")

    def test_user_can_login_with_email_and_password(self):
        response = self.client.post(
            self.login_url,
            {
                "email": "login@example.com",
                "password": "testpass123"
            }
        )

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(
            response,
            reverse("accounts:dashboard")
        )

    def test_user_cannot_login_with_wrong_password(self):
        response = self.client.post(
            self.login_url,
            {
                "email": "login@example.com",
                "password": "wrongpassword"
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_user_cannot_login_with_unknown_email(self):
        response = self.client.post(
            self.login_url,
            {
                "email": "unknown@example.com",
                "password": "testpass123"
            }
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)


class UserEmailNormalizationTests(TestCase):

    def test_email_is_saved_in_lowercase(self):
        user = User.objects.create_user(
            email="  ADMIN@Example.COM  ",
            password="testpass123"
        )

        self.assertEqual(user.email, "admin@example.com")

    def test_email_remains_lowercase_after_update_fields_save(self):
        user = User.objects.create_user(
            email="admin@example.com",
            password="testpass123"
        )

        user.email = "ADMIN@Example.COM"
        user.first_name = "Surojit"

        user.save(update_fields=["first_name"])

        user.refresh_from_db()

        self.assertEqual(user.email, "admin@example.com")
        self.assertEqual(user.first_name, "Surojit")

    def test_duplicate_email_with_different_case_is_rejected(self):
        User.objects.create_user(
            email="admin@example.com",
            password="testpass123"
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    email="ADMIN@EXAMPLE.COM",
                    password="testpass123"
                )


class InvitationServiceTests(TestCase):

    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin@example.com",
            password="testpass123"
        )

        self.project_manager = User.objects.create_user(
            email="manager@example.com",
            password="testpass123"
        )

        self.organization = Organization.objects.create(
            name="Invitation Test Organization"
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN
        )

        Membership.objects.create(
            user=self.project_manager,
            organization=self.organization,
            role=Membership.Role.PROJECT_MANAGER
        )

    def test_admin_can_create_invitation(self):
        invitation, raw_token = create_invitation(
            self.organization,
            self.admin,
            "NEWUSER@example.com",
            Membership.Role.AUDITOR
        )

        self.assertEqual(invitation.email, "newuser@example.com")
        self.assertEqual(invitation.role, Membership.Role.AUDITOR)
        self.assertEqual(
            invitation.token_hash,
            hash_invitation_token(raw_token)
        )
        self.assertNotEqual(invitation.token_hash, raw_token)

    def test_project_manager_can_invite_auditor(self):
        invitation, raw_token = create_invitation(
            self.organization,
            self.project_manager,
            "auditor@example.com",
            Membership.Role.AUDITOR
        )

        self.assertEqual(invitation.role, Membership.Role.AUDITOR)

    def test_project_manager_cannot_invite_admin(self):
        with self.assertRaises(PermissionDenied):
            create_invitation(
                self.organization,
                self.project_manager,
                "newadmin@example.com",
                Membership.Role.ADMIN
            )

    def test_non_member_cannot_create_invitation(self):
        outsider = User.objects.create_user(
            email="outsider@example.com",
            password="testpass123"
        )

        with self.assertRaises(PermissionDenied):
            create_invitation(
                self.organization,
                outsider,
                "newuser@example.com",
                Membership.Role.VIEWER
            )

    def test_inactive_admin_cannot_create_invitation(self):
        Membership.objects.filter(
            user=self.admin,
            organization=self.organization
        ).update(status=Membership.Status.INACTIVE)

        with self.assertRaises(PermissionDenied):
            create_invitation(
                self.organization,
                self.admin,
                "newuser@example.com",
                Membership.Role.VIEWER
            )

    def test_invalid_role_is_rejected(self):
        with self.assertRaises(ValidationError):
            create_invitation(
                self.organization,
                self.admin,
                "newuser@example.com",
                "INVALID_ROLE"
            )

    def test_new_invitation_revokes_previous_pending_invitation(self):
        first_invitation, _ = create_invitation(
            self.organization,
            self.admin,
            "newuser@example.com",
            Membership.Role.AUDITOR
        )

        second_invitation, _ = create_invitation(
            self.organization,
            self.admin,
            "NEWUSER@example.com",
            Membership.Role.VIEWER
        )

        first_invitation.refresh_from_db()

        self.assertIsNotNone(first_invitation.revoked_at)
        self.assertIsNone(second_invitation.revoked_at)
        self.assertEqual(
            Invitation.objects.filter(
                organization=self.organization,
                email="newuser@example.com",
                accepted_at__isnull=True,
                revoked_at__isnull=True
            ).count(),
            1
        )

    def test_empty_email_is_rejected(self):
        with self.assertRaises(ValidationError):
            create_invitation(
                self.organization,
                self.admin,
                "",
                Membership.Role.AUDITOR
            )

    def test_invalid_email_is_rejected(self):
        with self.assertRaises(ValidationError):
            create_invitation(
                self.organization,
                self.admin,
                "invalid-email",
                Membership.Role.AUDITOR
            )

    def test_existing_active_member_cannot_be_invited(self):
        existing_user = User.objects.create_user(
            email="existing@example.com",
            password="testpass123"
        )

        Membership.objects.create(
            user=existing_user,
            organization=self.organization,
            role=Membership.Role.VIEWER,
            status=Membership.Status.ACTIVE
        )

        with self.assertRaises(ValidationError):
            create_invitation(
                self.organization,
                self.admin,
                "existing@example.com",
                Membership.Role.AUDITOR
            )
