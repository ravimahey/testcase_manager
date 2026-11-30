"""Defect forms."""

from django import forms
from django.contrib.auth import get_user_model
from executions.models import TestExecution
from projects.models import Project
from testcases.models import TestCase
from .models import Defect, DefectAttachment

User = get_user_model()


class DefectForm(forms.ModelForm):
    class Meta:
        model = Defect
        fields = [
            "project",
            "title",
            "description",
            "test_case",
            "execution",
            "severity",
            "priority",
            "status",
            "assigned_to",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, project=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["project"].queryset = Project.objects.filter(status=Project.STATUS_ACTIVE)
        self.fields["assigned_to"].queryset = User.objects.filter(is_active=True).order_by("username")
        self.fields["assigned_to"].required = False
        self.fields["test_case"].required = False
        self.fields["execution"].required = False

        target_project = project or (self.instance.project if self.instance.pk else None)
        if target_project:
            self.fields["project"].initial = target_project
            self.fields["test_case"].queryset = TestCase.objects.filter(
                project=target_project, is_archived=False
            ).order_by("case_id")
            self.fields["execution"].queryset = TestExecution.objects.filter(
                project=target_project
            ).order_by("-created_at")


class DefectAttachmentForm(forms.ModelForm):
    class Meta:
        model = DefectAttachment
        fields = ["file"]
