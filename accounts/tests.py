from django.test import TestCase
from django.urls import reverse
from django.db import IntegrityError, transaction
from accounts.models import User, Organization, Membership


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