"""Tests for authentication, 48-hour invitations, RBAC permissions, and organization settings."""

from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from accounts.models import Invitation
from core.permissions import ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_TESTER, ROLE_VIEWER
from organization.models import OrganizationSettings

User = get_user_model()


class AccountsAndPermissionsTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("admin_u", "admin@test.com", "StrongPass123!")
        self.qa = User.objects.create_user("qa_u", "qa@test.com", "StrongPass123!")
        self.qa.profile.role = ROLE_QA_MANAGER
        self.qa.profile.save()

        self.tester = User.objects.create_user("tester_u", "tester@test.com", "StrongPass123!")
        self.tester.profile.role = ROLE_TESTER
        self.tester.profile.save()

        self.viewer = User.objects.create_user("viewer_u", "viewer@test.com", "StrongPass123!")
        self.viewer.profile.role = ROLE_VIEWER
        self.viewer.profile.save()

    def test_organization_singleton(self):
        org1 = OrganizationSettings.get_solo()
        org2 = OrganizationSettings(name="Updated Org")
        org2.save()
        self.assertEqual(OrganizationSettings.objects.count(), 1)
        self.assertEqual(OrganizationSettings.get_solo().name, "Updated Org")
        self.assertEqual(org1.pk, 1)

    def test_admin_can_access_users_and_settings_others_denied(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("accounts:user_list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("organization:settings")).status_code, 200)

        for user in (self.qa, self.tester, self.viewer):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse("accounts:user_list")).status_code, 403)
            self.assertEqual(self.client.get(reverse("organization:settings")).status_code, 403)

    def test_invitation_flow_and_48h_expiry(self):
        self.client.force_login(self.admin)
        resp = self.client.post(
            reverse("accounts:invite_user"),
            {"email": "newqa@test.com", "role": ROLE_QA_MANAGER},
        )
        self.assertEqual(resp.status_code, 302)
        inv = Invitation.objects.get(email="newqa@test.com")
        self.assertTrue(inv.is_valid)

        # Accept invitation
        self.client.logout()
        accept_url = reverse("accounts:accept_invitation", kwargs={"token": inv.token})
        resp = self.client.post(
            accept_url,
            {
                "username": "newqa",
                "first_name": "New",
                "last_name": "QA",
                "password": "ComplexPassword99!",
                "password_confirm": "ComplexPassword99!",
            },
        )
        self.assertEqual(resp.status_code, 302)
        new_user = User.objects.get(username="newqa")
        self.assertEqual(new_user.profile.role, ROLE_QA_MANAGER)
        inv.refresh_from_db()
        self.assertIsNotNone(inv.accepted_at)
        self.assertFalse(inv.is_valid)

    def test_expired_invitation_rejected(self):
        inv = Invitation.objects.create(
            email="expired@test.com",
            role=ROLE_TESTER,
            invited_by=self.admin,
            expires_at=timezone.now() - timedelta(hours=1),
        )
        self.assertTrue(inv.is_expired)
        resp = self.client.get(reverse("accounts:accept_invitation", kwargs={"token": inv.token}))
        self.assertEqual(resp.status_code, 400)
