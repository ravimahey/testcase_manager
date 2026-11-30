"""Tests for TestSuite management and reusable TestCase M2M relationships."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from core.permissions import ROLE_QA_MANAGER
from projects.models import Project
from testcases.models import TestCase as TCModel
from testsuites.models import TestSuite, TestSuiteCase

User = get_user_model()


class TestSuiteTests(TestCase):
    def setUp(self):
        self.qa = User.objects.create_user("qa_s", "qas@test.com", "StrongPass123!")
        self.qa.profile.role = ROLE_QA_MANAGER
        self.qa.profile.save()
        self.project = Project.objects.create(name="Payments", key="PAY", created_by=self.qa)
        self.tc1 = TCModel.objects.create(project=self.project, title="Checkout", created_by=self.qa)
        self.tc2 = TCModel.objects.create(project=self.project, title="Refund", created_by=self.qa)

    def test_reuse_testcase_across_suites_and_reorder(self):
        self.client.force_login(self.qa)
        suite1 = TestSuite.objects.create(project=self.project, name="Smoke Suite", created_by=self.qa)
        suite2 = TestSuite.objects.create(project=self.project, name="Regression Suite", created_by=self.qa)

        self.client.post(
            reverse("testsuites:add_cases", kwargs={"pk": suite1.pk}),
            {"case_ids": [self.tc1.pk, self.tc2.pk]},
        )
        self.client.post(
            reverse("testsuites:add_cases", kwargs={"pk": suite2.pk}),
            {"case_ids": [self.tc1.pk]},
        )

        # Original TestCase count remains 2 (no duplication)
        self.assertEqual(TCModel.objects.count(), 2)
        self.assertEqual(suite1.test_cases.count(), 2)
        self.assertEqual(suite2.test_cases.count(), 1)

        # Reorder tc2 up in suite1
        self.client.post(
            reverse("testsuites:reorder_case", kwargs={"pk": suite1.pk, "case_pk": self.tc2.pk, "direction": "up"})
        )
        first_in_suite = TestSuiteCase.objects.filter(suite=suite1).order_by("order").first()
        self.assertEqual(first_in_suite.test_case, self.tc2)
