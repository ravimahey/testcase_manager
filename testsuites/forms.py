"""TestSuite forms."""

from django import forms
from projects.models import Project
from testcases.models import Tag
from .models import TestSuite


class TestSuiteForm(forms.ModelForm):
    class Meta:
        model = TestSuite
        fields = ["project", "name", "description", "suite_type", "tags"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "tags": forms.CheckboxSelectMultiple(),
        }

    def __init__(self, *args, project=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["project"].queryset = Project.objects.filter(status=Project.STATUS_ACTIVE)
        target_project = project or (self.instance.project if self.instance.pk else None)
        if target_project:
            self.fields["project"].initial = target_project
            self.fields["tags"].queryset = Tag.objects.filter(project=target_project)
        else:
            self.fields["tags"].queryset = Tag.objects.none()
