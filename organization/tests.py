"""Tests for singleton organization settings and health check."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from core.permissions import ROLE_ADMIN, ROLE_TESTER
from .models import OrganizationSettings

User = get_user_model()


class OrganizationTests(TestCase):
    def test_singleton_enforcement(self):
        o1 = OrganizationSettings.get_solo()
        o2 = OrganizationSettings.objects.create(name="Second Org")
        self.assertEqual(o1.pk, 1)
        self.assertEqual(o2.pk, 1)
        self.assertEqual(OrganizationSettings.objects.count(), 1)

    def test_settings_admin_only(self):
        tester = User.objects.create_user(username="t1", password="StrongPassword123!")
        tester.profile.role = ROLE_TESTER
        tester.profile.save()
        self.client.login(username="t1", password="StrongPassword123!")
        self.assertEqual(self.client.get(reverse("organization:settings")).status_code, 403)

        admin = User.objects.create_user(username="a1", password="StrongPassword123!")
        admin.profile.role = ROLE_ADMIN
        admin.profile.save()
        self.client.login(username="a1", password="StrongPassword123!")
        resp = self.client.post(
            reverse("organization:settings"),
            {"name": "Acme QA", "tagline": "Quality First", "default_theme": "light"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(OrganizationSettings.get_solo().name, "Acme QA")

    def test_health_check(self):
        resp = self.client.get(reverse("core:health_check"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ok")
