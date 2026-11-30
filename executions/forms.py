"""Execution creation and runner forms."""

from django import forms
from django.contrib.auth import get_user_model
from projects.models import Project
from testsuites.models import TestSuite
from .models import ExecutionAttachment, TestExecution, TestExecutionResult

User = get_user_model()


class TestExecutionCreateForm(forms.Form):
    project = forms.ModelChoiceField(
        queryset=Project.objects.filter(status=Project.STATUS_ACTIVE).order_by("name")
    )
    suites = forms.ModelMultipleChoiceField(
        queryset=TestSuite.objects.none(),
        widget=forms.CheckboxSelectMultiple(),
    )
    name = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={"placeholder": "e.g. Release 1.2 Smoke Run"}),
    )
    environment = forms.CharField(
        max_length=80,
        initial="QA",
        widget=forms.TextInput(attrs={"placeholder": "QA / Staging / Production"}),
    )
    priority = forms.ChoiceField(choices=TestExecution.PRIORITY_CHOICES, initial="medium")
    assigned_users = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(is_active=True).order_by("username"),
        required=False,
        widget=forms.CheckboxSelectMultiple(),
    )
    notes = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Optional execution notes..."}),
    )

    def __init__(self, *args, project=None, **kwargs):
        super().__init__(*args, **kwargs)
        target_project = project
        if not target_project and self.data.get("project"):
            target_project = Project.objects.filter(pk=self.data.get("project")).first()
        if target_project:
            self.fields["project"].initial = target_project
            self.fields["suites"].queryset = TestSuite.objects.filter(
                project=target_project, is_archived=False
            ).order_by("suite_id")
        else:
            self.fields["suites"].queryset = TestSuite.objects.filter(is_archived=False).order_by("suite_id")


class TestExecutionResultForm(forms.ModelForm):
    class Meta:
        model = TestExecutionResult
        fields = ["status", "actual_result", "comment"]
        widgets = {
            "actual_result": forms.Textarea(attrs={"rows": 2, "placeholder": "Observed actual result..."}),
            "comment": forms.Textarea(attrs={"rows": 2, "placeholder": "Execution notes or observations..."}),
        }


class ExecutionAttachmentForm(forms.ModelForm):
    class Meta:
        model = ExecutionAttachment
        fields = ["file"]
