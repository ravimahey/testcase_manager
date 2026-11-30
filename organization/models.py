"""Singleton organization configuration model."""

from django.db import models
from core.validators import validate_image_file


class OrganizationSettings(models.Model):
    """Single-organization configuration (one row per deployment)."""

    THEME_LIGHT = "light"
    THEME_DARK = "dark"
    THEME_CHOICES = [
        (THEME_LIGHT, "Light"),
        (THEME_DARK, "Dark"),
    ]

    name = models.CharField(max_length=120, default="QA Organization")
    tagline = models.CharField(max_length=255, blank=True, default="Self-Hosted Test Management")
    logo = models.FileField(
        upload_to="org/",
        blank=True,
        null=True,
        validators=[validate_image_file],
    )
    default_theme = models.CharField(max_length=10, choices=THEME_CHOICES, default=THEME_LIGHT)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Organization Settings"
        verbose_name_plural = "Organization Settings"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.pk = 1
        if kwargs.get("force_insert") and self.__class__.objects.filter(pk=1).exists():
            kwargs.pop("force_insert", None)
        super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls):
        """Return the singleton OrganizationSettings instance, creating it if needed."""
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
