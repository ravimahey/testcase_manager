"""TestSuite and TestSuiteCase models (reusable M2M without duplicating test cases)."""

import re
from django.conf import settings
from django.db import models, transaction
from core.models import TimestampedModel
from projects.models import Project
from testcases.models import Tag, TestCase


class TestSuite(TimestampedModel):
    """Logical collection of reusable test cases within a project."""

    TYPE_SMOKE = "smoke"
    TYPE_REGRESSION = "regression"
    TYPE_SANITY = "sanity"
    TYPE_FUNCTIONAL = "functional"
    TYPE_INTEGRATION = "integration"
    TYPE_RELEASE = "release"
    TYPE_CUSTOM = "custom"
    SUITE_TYPE_CHOICES = [
        (TYPE_SMOKE, "Smoke Testing"),
        (TYPE_REGRESSION, "Regression Testing"),
        (TYPE_SANITY, "Sanity Testing"),
        (TYPE_FUNCTIONAL, "Functional Testing"),
        (TYPE_INTEGRATION, "Integration Testing"),
        (TYPE_RELEASE, "Release Testing"),
        (TYPE_CUSTOM, "Custom"),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="test_suites")
    suite_id = models.CharField(max_length=32, db_index=True, editable=False)
    name = models.CharField(max_length=200, db_index=True)
    description = models.TextField(blank=True)
    suite_type = models.CharField(
        max_length=20, choices=SUITE_TYPE_CHOICES, default=TYPE_FUNCTIONAL, db_index=True
    )
    tags = models.ManyToManyField(Tag, blank=True, related_name="test_suites")
    test_cases = models.ManyToManyField(
        TestCase,
        through="TestSuiteCase",
        related_name="test_suites",
        blank=True,
    )
    is_archived = models.BooleanField(default=False, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_test_suites",
    )

    class Meta:
        unique_together = [("project", "suite_id")]
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.suite_id}: {self.name}"

    def save(self, *args, **kwargs):
        if not self.suite_id and self.project_id:
            with transaction.atomic():
                prefix = f"{self.project.key}-TS-"
                existing = (
                    TestSuite.objects.select_for_update()
                    .filter(project_id=self.project_id, suite_id__startswith=prefix)
                    .values_list("suite_id", flat=True)
                )
                max_num = 0
                for sid in existing:
                    m = re.search(r"-(\d+)$", sid)
                    if m:
                        max_num = max(max_num, int(m.group(1)))
                self.suite_id = f"{prefix}{max_num + 1}"
        super().save(*args, **kwargs)


class TestSuiteCase(models.Model):
    """Explicit through-model for ordering test cases inside a suite."""

    suite = models.ForeignKey(TestSuite, on_delete=models.CASCADE, related_name="suite_cases")
    test_case = models.ForeignKey(TestCase, on_delete=models.CASCADE, related_name="suite_memberships")
    order = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = [("suite", "test_case")]
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.suite.suite_id} -> {self.test_case.case_id} (#{self.order})"
