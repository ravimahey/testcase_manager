"""Project forms."""

import re
from django import forms
from django.contrib.auth import get_user_model
from .models import Project

User = get_user_model()


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ["name", "key", "description", "status"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "key": forms.TextInput(attrs={"placeholder": "e.g. CORE", "style": "text-transform:uppercase"}),
        }

    def clean_key(self):
        key = self.cleaned_data["key"].strip().upper()
        if not re.match(r"^[A-Z0-9_-]{2,16}$", key):
            raise forms.ValidationError(
                "Project key must be 2–16 uppercase letters, numbers, underscores, or hyphens."
            )
        return key


class ProjectMemberForm(forms.Form):
    user = forms.ModelChoiceField(
        queryset=User.objects.filter(is_active=True).order_by("username"),
        label="Select user to add",
    )
