"""Tests for projects, test cases, dynamic steps, tags, bulk archive, and CSV export."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from core.permissions import ROLE_QA_MANAGER, ROLE_VIEWER
from projects.models import Project
from testcases.models import Tag, TestCase as TCModel, TestStep

User = get_user_model()


class ProjectAndTestCaseTests(TestCase):
    def setUp(self):
        self.qa = User.objects.create_user("qa", "qa@test.com", "StrongPass123!")
        self.qa.profile.role = ROLE_QA_MANAGER
        self.qa.profile.save()

        self.viewer = User.objects.create_user("viewer", "viewer@test.com", "StrongPass123!")
        self.viewer.profile.role = ROLE_VIEWER
        self.viewer.profile.save()

        self.project = Project.objects.create(name="Core App", key="CORE", created_by=self.qa)

    def test_viewer_cannot_create_project_or_testcase(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse("projects:create")).status_code, 403)
        self.assertEqual(self.client.get(reverse("testcases:create")).status_code, 403)

    def test_testcase_crud_steps_duplicate_bulk_and_csv(self):
        self.client.force_login(self.qa)
        tag = Tag.objects.create(project=self.project, name="Smoke", color="#10b981")

        # Create TestCase with 2 steps via formset
        resp = self.client.post(
            reverse("testcases:project_create", kwargs={"project_key": self.project.key}),
            {
                "project": self.project.pk,
                "title": "User Login Valid",
                "description": "Verify valid login",
                "preconditions": "User exists",
                "expected_result": "Dashboard loads",
                "priority": "high",
                "status": "ready",
                "case_type": "smoke",
                "component": "Auth",
                "tags": [tag.pk],
                "steps-TOTAL_FORMS": "2",
                "steps-INITIAL_FORMS": "0",
                "steps-MIN_NUM_FORMS": "0",
                "steps-MAX_NUM_FORMS": "1000",
                "steps-0-step_number": "1",
                "steps-0-action": "Enter username",
                "steps-0-expected_result": "Accepted",
                "steps-0-test_data": "admin",
                "steps-1-step_number": "2",
                "steps-1-action": "Click Login",
                "steps-1-expected_result": "Redirected",
                "steps-1-test_data": "",
            },
        )
        self.assertEqual(resp.status_code, 302)
        tc = TCModel.objects.get(title="User Login Valid")
        self.assertEqual(tc.case_id, "CORE-TC-1")
        self.assertEqual(tc.steps.count(), 2)

        # Duplicate
        self.client.post(reverse("testcases:duplicate", kwargs={"pk": tc.pk}))
        self.assertEqual(TCModel.objects.count(), 2)
        copy_tc = TCModel.objects.exclude(pk=tc.pk).first()
        self.assertEqual(copy_tc.case_id, "CORE-TC-2")
        self.assertEqual(copy_tc.steps.count(), 2)

        # CSV export
        csv_resp = self.client.get(
            reverse("testcases:project_list", kwargs={"project_key": self.project.key}) + "?export=csv"
        )
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn("CORE-TC-1", csv_resp.content.decode())

        # Bulk archive
        self.client.post(
            reverse("testcases:bulk_action"),
            {"selected_ids": [tc.pk, copy_tc.pk], "action": "archive"},
        )
        self.assertEqual(TCModel.objects.filter(is_archived=True).count(), 2)
