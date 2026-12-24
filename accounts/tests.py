from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.test import TestCase, Client, TransactionTestCase, skipUnlessDBFeature
from django.db import IntegrityError, transaction, close_old_connections
from django.urls import reverse

from django.core.exceptions import PermissionDenied, ValidationError
from django.contrib.auth.models import AnonymousUser
from django.utils import timezone
from datetime import timedelta

from accounts.models import User, Organization, Membership, Invitation
from accounts.services import (
    create_invitation,
    hash_invitation_token,
    accept_invitation,
)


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


@skipUnlessDBFeature("has_select_for_update")
class InvitationConcurrencyTests(TransactionTestCase):

    reset_sequences = True

    def setUp(self):
        self.admin = User.objects.create_user(
            email="concurrent-admin@example.com",
            password="testpass123"
        )

        self.organization = Organization.objects.create(
            name="Concurrency Test Organization"
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN
        )

    def test_concurrent_invitation_creation_is_serialized(self):
        barrier = Barrier(2)

        organization_id = self.organization.pk
        admin_id = self.admin.pk

        def create_invitation_in_thread():
            close_old_connections()

            try:
                barrier.wait(timeout=10)

                organization = Organization.objects.get(
                    pk=organization_id
                )

                admin = User.objects.get(pk=admin_id)

                invitation, raw_token = create_invitation(
                    organization,
                    admin,
                    "concurrent-user@example.com",
                    Membership.Role.AUDITOR
                )

                return invitation.pk

            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as executor:
            future_one = executor.submit(
                create_invitation_in_thread
            )

            future_two = executor.submit(
                create_invitation_in_thread
            )

            invitation_ids = [
                future_one.result(timeout=30),
                future_two.result(timeout=30)
            ]

        self.assertEqual(len(invitation_ids), 2)
        self.assertNotEqual(
            invitation_ids[0],
            invitation_ids[1]
        )

        invitations = Invitation.objects.filter(
            organization=self.organization,
            email="concurrent-user@example.com"
        )

        self.assertEqual(invitations.count(), 2)

        self.assertEqual(
            invitations.filter(
                accepted_at__isnull=True,
                revoked_at__isnull=True
            ).count(),
            1
        )

        self.assertEqual(
            invitations.filter(
                revoked_at__isnull=False
            ).count(),
            1
        )


class InvitationAcceptanceTests(TestCase):

    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin@example.com",
            password="testpass123"
        )

        self.invited_user = User.objects.create_user(
            email="invited@example.com",
            password="testpass123"
        )

        self.organization = Organization.objects.create(
            name="Acceptance Test Organization"
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN
        )

        self.invitation, self.raw_token = create_invitation(
            self.organization,
            self.admin,
            "invited@example.com",
            Membership.Role.AUDITOR
        )

    def test_user_without_email_cannot_accept_invitation(self):
        self.invited_user.email = ""

        with self.assertRaises(PermissionDenied):
            accept_invitation(
                self.raw_token,
                self.invited_user
            )

    def test_acceptance_creates_new_membership(self):
        membership = accept_invitation(
            self.raw_token,
            self.invited_user
        )

        self.assertEqual(membership.user, self.invited_user)
        self.assertEqual(membership.organization, self.organization)
        self.assertEqual(membership.role, Membership.Role.AUDITOR)
        self.assertEqual(membership.status, Membership.Status.ACTIVE)

        self.invitation.refresh_from_db()
        self.assertIsNotNone(self.invitation.accepted_at)

    def test_acceptance_reactivates_inactive_membership(self):
        existing_membership = Membership.objects.create(
            user=self.invited_user,
            organization=self.organization,
            role=Membership.Role.VIEWER,
            status=Membership.Status.INACTIVE
        )

        membership = accept_invitation(
            self.raw_token,
            self.invited_user
        )

        existing_membership.refresh_from_db()

        self.assertEqual(membership.id, existing_membership.id)
        self.assertEqual(membership.role, Membership.Role.AUDITOR)
        self.assertEqual(membership.status, Membership.Status.ACTIVE)

    def test_acceptance_reactivates_leaver_membership(self):
        existing_membership = Membership.objects.create(
            user=self.invited_user,
            organization=self.organization,
            role=Membership.Role.VIEWER,
            status=Membership.Status.LEAVER
        )

        membership = accept_invitation(
            self.raw_token,
            self.invited_user
        )

        existing_membership.refresh_from_db()

        self.assertEqual(membership.id, existing_membership.id)
        self.assertEqual(membership.status, Membership.Status.ACTIVE)

    def test_invalid_token_is_rejected(self):
        with self.assertRaises(ValidationError):
            accept_invitation(
                "invalid-token",
                self.invited_user
            )

    def test_expired_invitation_is_rejected(self):
        self.invitation.expires_at = (
            timezone.now() - timedelta(seconds=1)
        )
        self.invitation.save(update_fields=["expires_at"])

        with self.assertRaises(ValidationError):
            accept_invitation(
                self.raw_token,
                self.invited_user
            )

    def test_revoked_invitation_is_rejected(self):
        self.invitation.revoked_at = timezone.now()
        self.invitation.save(update_fields=["revoked_at"])

        with self.assertRaises(ValidationError):
            accept_invitation(
                self.raw_token,
                self.invited_user
            )

    def test_already_accepted_invitation_is_rejected(self):
        self.invitation.accepted_at = timezone.now()
        self.invitation.save(update_fields=["accepted_at"])

        with self.assertRaises(ValidationError):
            accept_invitation(
                self.raw_token,
                self.invited_user
            )

    def test_different_email_user_cannot_accept_invitation(self):
        another_user = User.objects.create_user(
            email="another@example.com",
            password="testpass123"
        )

        with self.assertRaises(PermissionDenied):
            accept_invitation(
                self.raw_token,
                another_user
            )

        self.assertFalse(
            Membership.objects.filter(
                user=another_user,
                organization=self.organization
            ).exists()
        )

    def test_existing_active_membership_is_rejected(self):
        Membership.objects.create(
            user=self.invited_user,
            organization=self.organization,
            role=Membership.Role.VIEWER,
            status=Membership.Status.ACTIVE
        )

        with self.assertRaises(ValidationError):
            accept_invitation(
                self.raw_token,
                self.invited_user
            )

    def test_anonymous_user_cannot_accept_invitation(self):
        with self.assertRaises(PermissionDenied):
            accept_invitation(
                self.raw_token,
                AnonymousUser()
            )

class InvitationAcceptanceViewTests(TestCase):

    def setUp(self):
        self.admin = User.objects.create_user(
            email="admin-view@example.com",
            password="testpass123"
        )

        self.invited_user = User.objects.create_user(
            email="invited-view@example.com",
            password="testpass123"
        )

        self.organization = Organization.objects.create(
            name="Invitation View Test Organization"
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN
        )

        self.invitation, self.raw_token = create_invitation(
            self.organization,
            self.admin,
            "invited-view@example.com",
            Membership.Role.AUDITOR
        )

        self.url = reverse(
            "accounts:invitation_accept",
            kwargs={"raw_token": self.raw_token}
        )

    def test_get_displays_confirmation_page(self):
        self.client.force_login(self.invited_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "accounts/invitation_accept.html"
        )

        self.assertFalse(
            Membership.objects.filter(
                user=self.invited_user,
                organization=self.organization
            ).exists()
        )

    def test_post_accepts_invitation(self):
        self.client.force_login(self.invited_user)

        response = self.client.post(self.url)

        self.assertRedirects(
            response,
            reverse(
                "accounts:organization_dashboard",
                kwargs={"organization_id": self.organization.id}
            )
        )

        membership = Membership.objects.get(
            user=self.invited_user,
            organization=self.organization
        )

        self.assertEqual(membership.role, Membership.Role.AUDITOR)
        self.assertEqual(membership.status, Membership.Status.ACTIVE)

        self.invitation.refresh_from_db()
        self.assertIsNotNone(self.invitation.accepted_at)

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(self.url)

        self.assertRedirects(
            response,
            f"{reverse('accounts:login')}?next={self.url}"
        )

    def test_invalid_token_redirects_to_dashboard(self):
        self.client.force_login(self.invited_user)

        invalid_url = reverse(
            "accounts:invitation_accept",
            kwargs={"raw_token": "invalid-token"}
        )

        response = self.client.post(invalid_url)

        self.assertRedirects(
            response,
            reverse("accounts:dashboard")
        )

        self.assertFalse(
            Membership.objects.filter(
                user=self.invited_user,
                organization=self.organization
            ).exists()
        )


class InvitationAcceptanceCsrfTests(TestCase):

    def setUp(self):
        self.admin = User.objects.create_user(
            email="csrf-admin@example.com",
            password="testpass123"
        )

        self.invited_user = User.objects.create_user(
            email="csrf-user@example.com",
            password="testpass123"
        )

        self.organization = Organization.objects.create(
            name="CSRF Test Organization"
        )

        Membership.objects.create(
            user=self.admin,
            organization=self.organization,
            role=Membership.Role.ADMIN
        )

        self.invitation, self.raw_token = create_invitation(
            self.organization,
            self.admin,
            "csrf-user@example.com",
            Membership.Role.AUDITOR
        )

        self.client = Client(enforce_csrf_checks=True)

        self.client.force_login(self.invited_user)

    def test_post_without_csrf_token_is_rejected(self):
        url = reverse(
            "accounts:invitation_accept",
            kwargs={"raw_token": self.raw_token}
        )

        response = self.client.post(url)

        self.assertEqual(response.status_code, 403)

        self.assertFalse(
            Membership.objects.filter(
                user=self.invited_user,
                organization=self.organization
            ).exists()
        )
