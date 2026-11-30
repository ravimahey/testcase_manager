"""Tests for TestExecution snapshots, result updates, defects, activity logs, and health check."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from activity.models import ActivityLog
from core.permissions import ROLE_TESTER
from defects.models import Defect
from executions.models import TestExecution, TestExecutionResult
from executions.services import create_execution_with_snapshots
from projects.models import Project
from testcases.models import TestCase as TCModel, TestStep
from testsuites.models import TestSuite, TestSuiteCase

User = get_user_model()


class ExecutionDefectAndActivityTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("adm", "adm@test.com", "StrongPass123!")
        self.tester = User.objects.create_user("tst", "tst@test.com", "StrongPass123!")
        self.tester.profile.role = ROLE_TESTER
        self.tester.profile.save()

        self.project = Project.objects.create(name="Web Portal", key="WEB", created_by=self.admin)
        self.tc = TCModel.objects.create(
            project=self.project,
            title="Original Title",
            expected_result="Original Expected",
            created_by=self.admin,
        )
        TestStep.objects.create(
            test_case=self.tc,
            step_number=1,
            action="Original Step Action",
            expected_result="Original Step Expected",
        )
        self.suite = TestSuite.objects.create(project=self.project, name="Release Suite", created_by=self.admin)
        TestSuiteCase.objects.create(suite=self.suite, test_case=self.tc, order=1)

    def test_execution_snapshot_is_immutable_when_testcase_edited(self):
        execution = create_execution_with_snapshots(
            project=self.project,
            name="Run 1",
            suites=[self.suite],
            assigned_users=[self.tester],
            environment="Staging",
            priority="high",
            notes="",
            started_by=self.tester,
        )
        result = execution.results.first()
        self.assertEqual(result.title_snapshot, "Original Title")
        self.assertEqual(result.steps_snapshot[0]["action"], "Original Step Action")

        # Edit original TestCase and Step
        self.tc.title = "Modified Title"
        self.tc.save()
        step = self.tc.steps.first()
        step.action = "Modified Step Action"
        step.save()

        # Historical snapshot must remain unchanged
        result.refresh_from_db()
        self.assertEqual(result.title_snapshot, "Original Title")
        self.assertEqual(result.steps_snapshot[0]["action"], "Original Step Action")

    def test_runner_result_update_progress_defect_and_completion(self):
        execution = create_execution_with_snapshots(
            project=self.project,
            name="Run 2",
            suites=[self.suite],
            assigned_users=[self.tester],
            environment="QA",
            priority="medium",
            notes="",
            started_by=self.tester,
        )
        result = execution.results.first()
        self.client.force_login(self.tester)

        # Mark as Fail
        self.client.post(
            reverse("executions:update_result", kwargs={"pk": execution.pk, "result_pk": result.pk}),
            {"status": "fail", "actual_result": "500 Error", "comment": "Reproducible"},
        )
        result.refresh_from_db()
        self.assertEqual(result.status, "fail")
        self.assertEqual(result.actual_result, "500 Error")

        stats = execution.get_stats()
        self.assertEqual(stats["failed"], 1)
        self.assertEqual(stats["progress_pct"], 100)
        # Execution should NOT auto-complete
        execution.refresh_from_db()
        self.assertEqual(execution.status, TestExecution.STATUS_IN_PROGRESS)

        # Report defect linked to execution result
        self.client.post(
            reverse("defects:create") + f"?result={result.pk}",
            {
                "project": self.project.pk,
                "title": "Login 500 error",
                "description": "Crashes on submit",
                "test_case": self.tc.pk,
                "execution": execution.pk,
                "execution_result_id": result.pk,
                "severity": "critical",
                "priority": "high",
                "status": "open",
            },
        )
        defect = Defect.objects.get(title="Login 500 error")
        self.assertEqual(defect.defect_id, "WEB-DEF-1")
        self.assertEqual(defect.execution_result, result)
        self.assertTrue(ActivityLog.objects.filter(entity_id=defect.defect_id).exists())

        # Explicitly complete execution
        self.client.post(reverse("executions:complete", kwargs={"pk": execution.pk}), {"action": "complete"})
        execution.refresh_from_db()
        self.assertEqual(execution.status, TestExecution.STATUS_COMPLETED)
        self.assertIsNotNone(execution.completed_at)

    def test_health_check_endpoint(self):
        resp = self.client.get(reverse("core:health_check"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["status"], "ok")
