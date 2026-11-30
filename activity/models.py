"""Activity and audit log model."""

from django.conf import settings
from django.db import models
from projects.models import Project


class ActivityLog(models.Model):
    """Immutable audit log for key organization and project actions."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="activity_logs",
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="activities",
    )
    action = models.CharField(max_length=64, db_index=True)
    entity_type = models.CharField(max_length=64, db_index=True)
    entity_id = models.CharField(max_length=64, blank=True)
    description = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["project", "-timestamp"]),
        ]

    def __str__(self):
        return f"{self.action} ({self.entity_type} {self.entity_id})"
