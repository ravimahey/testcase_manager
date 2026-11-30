"""TestCase, TestStep, and project-scoped Tag models."""

import re
from django.conf import settings
from django.db import models, transaction
from core.models import TimestampedModel
from projects.models import Project


class Tag(models.Model):
    """Project-scoped reusable tag for categorizing test cases and suites."""

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="tags")
    name = models.CharField(max_length=50)
    color = models.CharField(max_length=7, default="#6366f1")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("project", "name")]
        ordering = ["name"]

    def __str__(self):
        return self.name


class TestCase(TimestampedModel):
    """Core test case entity belonging to a single project."""

    PRIORITY_CRITICAL = "critical"
    PRIORITY_HIGH = "high"
    PRIORITY_MEDIUM = "medium"
    PRIORITY_LOW = "low"
    PRIORITY_CHOICES = [
        (PRIORITY_CRITICAL, "Critical"),
        (PRIORITY_HIGH, "High"),
        (PRIORITY_MEDIUM, "Medium"),
        (PRIORITY_LOW, "Low"),
    ]

    STATUS_DRAFT = "draft"
    STATUS_READY = "ready"
    STATUS_DEPRECATED = "deprecated"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "Draft"),
        (STATUS_READY, "Ready"),
        (STATUS_DEPRECATED, "Deprecated"),
    ]

    TYPE_FUNCTIONAL = "functional"
    TYPE_REGRESSION = "regression"
    TYPE_SMOKE = "smoke"
    TYPE_INTEGRATION = "integration"
    TYPE_UI = "ui"
    TYPE_API = "api"
    TYPE_PERFORMANCE = "performance"
    TYPE_SECURITY = "security"
    TYPE_CHOICES = [
        (TYPE_FUNCTIONAL, "Functional"),
        (TYPE_REGRESSION, "Regression"),
        (TYPE_SMOKE, "Smoke"),
        (TYPE_INTEGRATION, "Integration"),
        (TYPE_UI, "UI"),
        (TYPE_API, "API"),
        (TYPE_PERFORMANCE, "Performance"),
        (TYPE_SECURITY, "Security"),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="test_cases")
    case_id = models.CharField(max_length=32, db_index=True, editable=False)
    title = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True)
    preconditions = models.TextField(blank=True)
    expected_result = models.TextField(blank=True)
    priority = models.CharField(
        max_length=20, choices=PRIORITY_CHOICES, default=PRIORITY_MEDIUM, db_index=True
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_READY, db_index=True
    )
    case_type = models.CharField(
        max_length=20, choices=TYPE_CHOICES, default=TYPE_FUNCTIONAL, db_index=True
    )
    component = models.CharField(max_length=100, blank=True, db_index=True)
    tags = models.ManyToManyField(Tag, blank=True, related_name="test_cases")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="created_test_cases",
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_test_cases",
    )
    is_archived = models.BooleanField(default=False, db_index=True)

    class Meta:
        unique_together = [("project", "case_id")]
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "is_archived", "status"]),
            models.Index(fields=["project", "priority"]),
        ]

    def __str__(self):
        return f"{self.case_id}: {self.title}"

    def save(self, *args, **kwargs):
        if not self.case_id and self.project_id:
            with transaction.atomic():
                prefix = f"{self.project.key}-TC-"
                existing = (
                    TestCase.objects.select_for_update()
                    .filter(project_id=self.project_id, case_id__startswith=prefix)
                    .values_list("case_id", flat=True)
                )
                max_num = 0
                for cid in existing:
                    m = re.search(r"-(\d+)$", cid)
                    if m:
                        max_num = max(max_num, int(m.group(1)))
                self.case_id = f"{prefix}{max_num + 1}"
        super().save(*args, **kwargs)


class TestStep(models.Model):
    """Ordered test step within a TestCase."""

    test_case = models.ForeignKey(TestCase, on_delete=models.CASCADE, related_name="steps")
    step_number = models.PositiveIntegerField()
    action = models.TextField()
    expected_result = models.TextField(blank=True)
    test_data = models.TextField(blank=True)

    class Meta:
        ordering = ["step_number", "id"]

    def __str__(self):
        return f"{self.test_case.case_id} Step {self.step_number}"
