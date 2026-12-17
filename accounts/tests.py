
from django.test import TestCase
from django.urls import reverse

from accounts.models import User, Organization, Membership


class OrganizationPermissionTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="admin_test",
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
            username="nonmember",
            password="testpass123"
        )

        self.client.force_login(non_member)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 403)

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)
