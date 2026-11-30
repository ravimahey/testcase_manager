"""Activity logging service helper."""

from .models import ActivityLog


def log_activity(*, user, action, entity_type, entity_id="", description="", project=None):
    """Record an audit log entry."""
    return ActivityLog.objects.create(
        user=user if (user and getattr(user, "is_authenticated", False)) else None,
        project=project,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        description=description,
    )
