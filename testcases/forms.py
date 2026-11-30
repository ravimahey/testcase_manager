"""Forms for TestCase, TestStep formset, and Tag."""

from django import forms
from django.contrib.auth import get_user_model
from django.forms import inlineformset_factory
from projects.models import Project
from .models import Tag, TestCase, TestStep

User = get_user_model()


class TagForm(forms.ModelForm):
    class Meta:
        model = Tag
        fields = ["name", "color"]
        widgets = {
            "color": forms.TextInput(attrs={"type": "color", "class": "!w-14 !h-9 !p-1"}),
        }


class TestCaseForm(forms.ModelForm):
    class Meta:
        model = TestCase
        fields = [
            "project",
            "title",
            "description",
            "preconditions",
            "expected_result",
            "priority",
            "status",
            "case_type",
            "component",
            "tags",
            "assigned_to",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "preconditions": forms.Textarea(attrs={"rows": 2}),
            "expected_result": forms.Textarea(attrs={"rows": 2}),
            "tags": forms.CheckboxSelectMultiple(),
        }

    def __init__(self, *args, project=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["project"].queryset = Project.objects.filter(status=Project.STATUS_ACTIVE)
        self.fields["assigned_to"].queryset = User.objects.filter(is_active=True).order_by("username")
        self.fields["assigned_to"].required = False

        target_project = project or (self.instance.project if self.instance.pk else None)
        if target_project:
            self.fields["project"].initial = target_project
            self.fields["tags"].queryset = Tag.objects.filter(project=target_project)
        else:
            self.fields["tags"].queryset = Tag.objects.none()


class TestStepForm(forms.ModelForm):
    class Meta:
        model = TestStep
        fields = ["step_number", "action", "expected_result", "test_data"]
        widgets = {
            "step_number": forms.NumberInput(attrs={"min": 1, "class": "step-number-input"}),
            "action": forms.Textarea(attrs={"rows": 2, "placeholder": "Action to perform"}),
            "expected_result": forms.Textarea(attrs={"rows": 2, "placeholder": "Expected outcome"}),
            "test_data": forms.Textarea(attrs={"rows": 2, "placeholder": "Optional test data"}),
        }


TestStepFormSet = inlineformset_factory(
    TestCase,
    TestStep,
    form=TestStepForm,
    extra=1,
    can_delete=True,
)
