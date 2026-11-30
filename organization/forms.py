"""Forms for organization settings."""

from django import forms
from .models import OrganizationSettings


class OrganizationSettingsForm(forms.ModelForm):
    clear_logo = forms.BooleanField(required=False, label="Remove current logo")

    class Meta:
        model = OrganizationSettings
        fields = ["name", "tagline", "logo", "default_theme"]

    def save(self, commit=True):
        instance = super().save(commit=False)
        if self.cleaned_data.get("clear_logo") and instance.logo:
            instance.logo.delete(save=False)
            instance.logo = None
        if commit:
            instance.save()
        return instance
