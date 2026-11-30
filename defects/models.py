"""Lightweight defect tracking models."""

import re
from django.conf import settings
from django.db import models, transaction
from core.models import TimestampedModel
from core.validators import validate_attachment_file
from executions.models import TestExecution, TestExecutionResult
from projects.models import Project
from testcases.models import TestCase


class Defect(TimestampedModel):
    """Lightweight bug/issue linked to a project and optionally a test case or execution."""

    SEVERITY_CRITICAL = "critical"
    SEVERITY_HIGH = "high"
    SEVERITY_MEDIUM = "medium"
    SEVERITY_LOW = "low"
    SEVERITY_CHOICES = [
        (SEVERITY_CRITICAL, "Critical"),
        (SEVERITY_HIGH, "High"),
        (SEVERITY_MEDIUM, "Medium"),
        (SEVERITY_LOW, "Low"),
    ]

    STATUS_OPEN = "open"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_RESOLVED = "resolved"
    STATUS_CLOSED = "closed"
    STATUS_REOPENED = "reopened"
    STATUS_CHOICES = [
        (STATUS_OPEN, "Open"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_RESOLVED, "Resolved"),
        (STATUS_CLOSED, "Closed"),
        (STATUS_REOPENED, "Reopened"),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="defects")
    defect_id = models.CharField(max_length=32, db_index=True, editable=False)
    title = models.CharField(max_length=255, db_index=True)
    description = models.TextField(blank=True)
    test_case = models.ForeignKey(
        TestCase, on_delete=models.SET_NULL, null=True, blank=True, related_name="defects"
    )
    execution = models.ForeignKey(
        TestExecution, on_delete=models.SET_NULL, null=True, blank=True, related_name="defects"
    )
    execution_result = models.ForeignKey(
        TestExecutionResult, on_delete=models.SET_NULL, null=True, blank=True, related_name="defects"
    )
    severity = models.CharField(
        max_length=20, choices=SEVERITY_CHOICES, default=SEVERITY_MEDIUM, db_index=True
    )
    priority = models.CharField(
        max_length=20, choices=SEVERITY_CHOICES, default=SEVERITY_MEDIUM, db_index=True
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_OPEN, db_index=True
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_defects",
    )
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="reported_defects",
    )

    class Meta:
        unique_together = [("project", "defect_id")]
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "status"]),
        ]

    def __str__(self):
        return f"{self.defect_id}: {self.title}"

    def save(self, *args, **kwargs):
        if not self.defect_id and self.project_id:
            with transaction.atomic():
                prefix = f"{self.project.key}-DEF-"
                existing = (
                    Defect.objects.select_for_update()
                    .filter(project_id=self.project_id, defect_id__startswith=prefix)
                    .values_list("defect_id", flat=True)
                )
                max_num = 0
                for did in existing:
                    m = re.search(r"-(\d+)$", did)
                    if m:
                        max_num = max(max_num, int(m.group(1)))
                self.defect_id = f"{prefix}{max_num + 1}"
        super().save(*args, **kwargs)


class DefectAttachment(models.Model):
    """File attachment on a Defect."""

    defect = models.ForeignKey(Defect, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(
        upload_to="attachments/defects/%Y/%m/",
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
