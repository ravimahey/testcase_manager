"""TestExecution, ExecutionSuite, TestExecutionResult (with immutable snapshots), and ExecutionAttachment."""

import re
from django.conf import settings
from django.db import models, transaction
from django.db.models import Count, Q
from core.models import TimestampedModel
from core.validators import validate_attachment_file
from projects.models import Project
from testcases.models import TestCase
from testsuites.models import TestSuite


class TestExecution(TimestampedModel):
    """A test execution run covering one or more test suites in a project."""

    STATUS_NOT_STARTED = "not_started"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_COMPLETED = "completed"
    STATUS_ABORTED = "aborted"
    STATUS_CHOICES = [
        (STATUS_NOT_STARTED, "Not Started"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_ABORTED, "Aborted"),
    ]

    PRIORITY_CHOICES = TestCase.PRIORITY_CHOICES

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="executions")
    execution_id = models.CharField(max_length=32, db_index=True, editable=False)
    name = models.CharField(max_length=200, db_index=True)
    suites = models.ManyToManyField(TestSuite, through="ExecutionSuite", related_name="executions")
    assigned_users = models.ManyToManyField(
        settings.AUTH_USER_MODEL, blank=True, related_name="assigned_executions"
    )
    environment = models.CharField(max_length=80, default="QA", db_index=True)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default="medium")
    notes = models.TextField(blank=True)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_NOT_STARTED, db_index=True
    )
    started_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="started_executions",
    )
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("project", "execution_id")]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.execution_id}: {self.name}"

    def save(self, *args, **kwargs):
        if not self.execution_id and self.project_id:
            with transaction.atomic():
                prefix = f"{self.project.key}-EX-"
                existing = (
                    TestExecution.objects.select_for_update()
                    .filter(project_id=self.project_id, execution_id__startswith=prefix)
                    .values_list("execution_id", flat=True)
                )
                max_num = 0
                for eid in existing:
                    m = re.search(r"-(\d+)$", eid)
                    if m:
                        max_num = max(max_num, int(m.group(1)))
                self.execution_id = f"{prefix}{max_num + 1}"
        super().save(*args, **kwargs)

    def get_stats(self):
        """Return aggregated counts and percentages for this execution."""
        agg = self.results.aggregate(
            total=Count("id"),
            passed=Count("id", filter=Q(status=TestExecutionResult.STATUS_PASS)),
            failed=Count("id", filter=Q(status=TestExecutionResult.STATUS_FAIL)),
            blocked=Count("id", filter=Q(status=TestExecutionResult.STATUS_BLOCKED)),
            skipped=Count("id", filter=Q(status=TestExecutionResult.STATUS_SKIPPED)),
            not_run=Count("id", filter=Q(status=TestExecutionResult.STATUS_NOT_RUN)),
        )
        total = agg["total"] or 0
        executed = total - (agg["not_run"] or 0)
        return {
            **agg,
            "executed": executed,
            "progress_pct": round((executed / total) * 100) if total else 0,
            "pass_pct": round((agg["passed"] / total) * 100, 1) if total else 0,
            "fail_pct": round((agg["failed"] / total) * 100, 1) if total else 0,
        }


class ExecutionSuite(models.Model):
    """Through-model linking a TestExecution to one or more TestSuites."""

    execution = models.ForeignKey(TestExecution, on_delete=models.CASCADE, related_name="execution_suites")
    suite = models.ForeignKey(TestSuite, on_delete=models.CASCADE, related_name="execution_links")

    class Meta:
        unique_together = [("execution", "suite")]


class TestExecutionResult(TimestampedModel):
    """Independent per-case execution result with immutable snapshot of the TestCase at run creation."""

    STATUS_NOT_RUN = "not_run"
    STATUS_PASS = "pass"
    STATUS_FAIL = "fail"
    STATUS_BLOCKED = "blocked"
    STATUS_SKIPPED = "skipped"
    STATUS_CHOICES = [
        (STATUS_NOT_RUN, "Not Run"),
        (STATUS_PASS, "Pass"),
        (STATUS_FAIL, "Fail"),
        (STATUS_BLOCKED, "Blocked"),
        (STATUS_SKIPPED, "Skipped"),
    ]

    execution = models.ForeignKey(TestExecution, on_delete=models.CASCADE, related_name="results")
    test_case = models.ForeignKey(
        TestCase, on_delete=models.SET_NULL, null=True, blank=True, related_name="execution_results"
    )
    order = models.PositiveIntegerField(default=1)

    # Immutable snapshot fields
    case_id_snapshot = models.CharField(max_length=32)
    title_snapshot = models.CharField(max_length=255)
    description_snapshot = models.TextField(blank=True)
    preconditions_snapshot = models.TextField(blank=True)
    expected_result_snapshot = models.TextField(blank=True)
    priority_snapshot = models.CharField(max_length=20, default="medium")
    case_type_snapshot = models.CharField(max_length=20, default="functional")
    steps_snapshot = models.JSONField(default=list, blank=True)

    # Execution outcome
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_NOT_RUN, db_index=True
    )
    actual_result = models.TextField(blank=True)
    comment = models.TextField(blank=True)
    executed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="executed_results",
    )
    executed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["order", "id"]
        indexes = [
            models.Index(fields=["execution", "status"]),
        ]

    def __str__(self):
        return f"{self.execution.execution_id} - {self.case_id_snapshot} ({self.status})"


class ExecutionAttachment(models.Model):
    """Evidence file uploaded during a test execution result."""

    execution_result = models.ForeignKey(
        TestExecutionResult, on_delete=models.CASCADE, related_name="attachments"
    )
    file = models.FileField(
        upload_to="attachments/executions/%Y/%m/",
        validators=[validate_attachment_file],
    )
    original_filename = models.CharField(max_length=255)
    file_size = models.PositiveIntegerField(default=0)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.original_filename
