"""User profile and email invitation models."""

import secrets
from datetime import timedelta
from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from core.models import TimestampedModel
from core.permissions import ROLE_ADMIN, ROLE_CHOICES, ROLE_TESTER


class UserProfile(TimestampedModel):
    """Stores organization role and UI preferences for each user."""

    THEME_SYSTEM = "system"
    THEME_LIGHT = "light"
    THEME_DARK = "dark"
    THEME_PREFERENCES = [
        (THEME_SYSTEM, "System / Org Default"),
        (THEME_LIGHT, "Light"),
        (THEME_DARK, "Dark"),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_TESTER, db_index=True)
    job_title = models.CharField(max_length=100, blank=True)
    theme_preference = models.CharField(
        max_length=10,
        choices=THEME_PREFERENCES,
        default=THEME_SYSTEM,
    )

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_or_sync_user_profile(sender, instance, created, **kwargs):
    """Automatically create a UserProfile when a User is created."""
    if created:
        default_role = ROLE_ADMIN if instance.is_superuser else ROLE_TESTER
        UserProfile.objects.get_or_create(user=instance, defaults={"role": default_role})


def default_invitation_expiry():
    return timezone.now() + timedelta(hours=getattr(settings, "INVITATION_EXPIRY_HOURS", 48))


def generate_invitation_token():
    return secrets.token_urlsafe(32)


class Invitation(models.Model):
    """Email invitation with a 48-hour cryptographic token."""

    email = models.EmailField(db_index=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_TESTER)
    token = models.CharField(
        max_length=128,
        unique=True,
        default=generate_invitation_token,
        db_index=True,
    )
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="sent_invitations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(default=default_invitation_expiry)
    accepted_at = models.DateTimeField(null=True, blank=True)
    is_revoked = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Invite {self.email} ({self.role})"

    @property
    def is_expired(self):
        return timezone.now() >= self.expires_at

    @property
    def is_valid(self):
        return not self.is_revoked and self.accepted_at is None and not self.is_expired
