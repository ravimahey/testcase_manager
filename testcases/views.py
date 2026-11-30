"""TestCase and Tag management views."""

import csv
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from core.permissions import ROLE_ADMIN, ROLE_QA_MANAGER, role_required
from projects.models import Project
from .forms import TagForm, TestCaseForm, TestStepFormSet
from .models import Tag, TestCase, TestStep

User = get_user_model()


@login_required
def testcase_list_view(request, project_key=None):
    """List, search, filter, bulk-archive, and export test cases."""
    project = None
    if project_key:
        project = get_object_or_404(Project, key=project_key)

    qs = TestCase.objects.select_related("project", "created_by", "assigned_to").prefetch_related("tags")
    if project:
        qs = qs.filter(project=project)

    show_archived = request.GET.get("archived") == "1"
    qs = qs.filter(is_archived=show_archived)

    query = request.GET.get("q", "").strip()
    priority = request.GET.get("priority", "").strip()
    status = request.GET.get("status", "").strip()
    case_type = request.GET.get("type", "").strip()
    tag_id = request.GET.get("tag", "").strip()
    creator_id = request.GET.get("creator", "").strip()
    assignee_id = request.GET.get("assignee", "").strip()

    if query:
        qs = qs.filter(
            Q(case_id__icontains=query)
            | Q(title__icontains=query)
            | Q(component__icontains=query)
            | Q(description__icontains=query)
        )
    if priority:
        qs = qs.filter(priority=priority)
    if status:
        qs = qs.filter(status=status)
    if case_type:
        qs = qs.filter(case_type=case_type)
    if tag_id:
        qs = qs.filter(tags__id=tag_id)
    if creator_id:
        qs = qs.filter(created_by_id=creator_id)
    if assignee_id:
        qs = qs.filter(assigned_to_id=assignee_id)

    qs = qs.distinct().order_by("-created_at")

    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv")
        filename = f"{project.key}_testcases.csv" if project else "all_testcases.csv"
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        writer = csv.writer(response)
        writer.writerow([
            "Case ID", "Project", "Title", "Priority", "Status", "Type",
            "Component", "Tags", "Assigned To", "Created By", "Created At",
        ])
        for tc in qs:
            writer.writerow([
                tc.case_id,
                tc.project.key,
                tc.title,
                tc.get_priority_display(),
                tc.get_status_display(),
                tc.get_case_type_display(),
                tc.component,
                ", ".join(t.name for t in tc.tags.all()),
                tc.assigned_to.username if tc.assigned_to else "",
                tc.created_by.username if tc.created_by else "",
                tc.created_at.strftime("%Y-%m-%d %H:%M"),
            ])
        return response

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    tags = Tag.objects.filter(project=project) if project else Tag.objects.select_related("project").all()
    users = User.objects.filter(is_active=True).order_by("username")

    return render(
        request,
        "testcases/testcase_list.html",
        {
            "project": project,
            "current_project": project,
            "page_obj": page_obj,
            "tags": tags,
            "users": users,
            "query": query,
            "priority": priority,
            "status": status,
            "case_type": case_type,
            "tag_id": tag_id,
            "creator_id": creator_id,
            "assignee_id": assignee_id,
            "show_archived": show_archived,
            "priority_choices": TestCase.PRIORITY_CHOICES,
            "status_choices": TestCase.STATUS_CHOICES,
            "type_choices": TestCase.TYPE_CHOICES,
        },
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
def testcase_create_view(request, project_key=None):
    """Create a test case with ordered test steps."""
    project = get_object_or_404(Project, key=project_key) if project_key else None
    if not project:
        first_project_id = request.POST.get("project") or request.GET.get("project")
        if first_project_id:
            project = Project.objects.filter(pk=first_project_id).first()
        if not project:
            project = Project.objects.filter(status=Project.STATUS_ACTIVE).first()

    if request.method == "POST":
        form = TestCaseForm(request.POST, project=project)
        formset = TestStepFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                tc = form.save(commit=False)
                tc.created_by = request.user
                tc.save()
                form.save_m2m()
                formset.instance = tc
                steps = formset.save(commit=False)
                for obj in formset.deleted_objects:
                    obj.delete()
                for idx, step in enumerate(sorted(steps, key=lambda s: s.step_number or 999), start=1):
                    step.test_case = tc
                    step.step_number = idx
                    step.save()
                # Renumber all remaining steps cleanly
                for idx, step in enumerate(tc.steps.order_by("step_number", "id"), start=1):
                    if step.step_number != idx:
                        step.step_number = idx
                        step.save(update_fields=["step_number"])

            try:
                from activity.services import log_activity

                log_activity(
                    user=request.user,
                    project=tc.project,
                    action="testcase_created",
                    entity_type="TestCase",
                    entity_id=tc.case_id,
                    description=f"Created test case {tc.case_id}: {tc.title}",
                )
            except Exception:
                pass
            messages.success(request, f"Test case {tc.case_id} created.")
            return redirect("testcases:detail", pk=tc.pk)
    else:
        form = TestCaseForm(project=project)
        formset = TestStepFormSet(initial=[{"step_number": 1}])

    return render(
        request,
        "testcases/testcase_form.html",
        {
            "form": form,
            "formset": formset,
            "project": project,
            "current_project": project,
            "is_create": True,
        },
    )


@login_required
def testcase_detail_view(request, pk):
    """Display full test case details, steps, and suites."""
    tc = get_object_or_404(
        TestCase.objects.select_related("project", "created_by", "assigned_to").prefetch_related(
            "tags", "steps"
        ),
        pk=pk,
    )
    return render(
        request,
        "testcases/testcase_detail.html",
        {
            "tc": tc,
            "project": tc.project,
            "current_project": tc.project,
        },
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
def testcase_edit_view(request, pk):
    """Edit test case and its steps."""
    tc = get_object_or_404(TestCase, pk=pk)
    if request.method == "POST":
        form = TestCaseForm(request.POST, instance=tc, project=tc.project)
        formset = TestStepFormSet(request.POST, instance=tc)
        if form.is_valid() and formset.is_valid():
            with transaction.atomic():
                tc = form.save()
                formset.save()
                for idx, step in enumerate(tc.steps.order_by("step_number", "id"), start=1):
                    if step.step_number != idx:
                        step.step_number = idx
                        step.save(update_fields=["step_number"])

            try:
                from activity.services import log_activity

                log_activity(
                    user=request.user,
                    project=tc.project,
                    action="testcase_updated",
                    entity_type="TestCase",
                    entity_id=tc.case_id,
                    description=f"Updated test case {tc.case_id}: {tc.title}",
                )
            except Exception:
                pass
            messages.success(request, f"Test case {tc.case_id} updated.")
            return redirect("testcases:detail", pk=tc.pk)
    else:
        form = TestCaseForm(instance=tc, project=tc.project)
        formset = TestStepFormSet(instance=tc)

    return render(
        request,
        "testcases/testcase_form.html",
        {
            "form": form,
            "formset": formset,
            "tc": tc,
            "project": tc.project,
            "current_project": tc.project,
            "is_create": False,
        },
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
@require_POST
def testcase_duplicate_view(request, pk):
    """Duplicate a test case along with its steps and tags."""
    orig = get_object_or_404(TestCase.objects.prefetch_related("tags", "steps"), pk=pk)
    with transaction.atomic():
        copy = TestCase.objects.create(
            project=orig.project,
            title=f"{orig.title} (Copy)",
            description=orig.description,
            preconditions=orig.preconditions,
            expected_result=orig.expected_result,
            priority=orig.priority,
            status=TestCase.STATUS_DRAFT,
            case_type=orig.case_type,
            component=orig.component,
            created_by=request.user,
            assigned_to=orig.assigned_to,
        )
        copy.tags.set(orig.tags.all())
        for step in orig.steps.all():
            TestStep.objects.create(
                test_case=copy,
                step_number=step.step_number,
                action=step.action,
                expected_result=step.expected_result,
                test_data=step.test_data,
            )
    messages.success(request, f"Duplicated as {copy.case_id}.")
    return redirect("testcases:edit", pk=copy.pk)


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
@require_POST
def testcase_archive_view(request, pk):
    """Archive or unarchive a single test case."""
    tc = get_object_or_404(TestCase, pk=pk)
    tc.is_archived = not tc.is_archived
    tc.save(update_fields=["is_archived"])
    state = "archived" if tc.is_archived else "restored"
    messages.success(request, f"Test case {tc.case_id} {state}.")
    return redirect("testcases:project_list", project_key=tc.project.key)


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
@require_POST
def testcase_bulk_action_view(request):
    """Bulk archive or restore selected test cases."""
    ids = request.POST.getlist("selected_ids")
    action = request.POST.get("action", "archive")
    if ids:
        if action == "restore":
            count = TestCase.objects.filter(pk__in=ids).update(is_archived=False)
            messages.success(request, f"Restored {count} test case(s).")
        else:
            count = TestCase.objects.filter(pk__in=ids).update(is_archived=True)
            messages.success(request, f"Archived {count} test case(s).")
    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER") or "/testcases/"
    return redirect(next_url)


@login_required
def tag_list_view(request, project_key):
    """Manage project-scoped tags (create, search, list)."""
    project = get_object_or_404(Project, key=project_key)
    query = request.GET.get("q", "").strip()
    tags = Tag.objects.filter(project=project)
    if query:
        tags = tags.filter(name__icontains=query)

    if request.method == "POST":
        if request.user.profile.role not in (ROLE_ADMIN, ROLE_QA_MANAGER) and not request.user.is_superuser:
            messages.error(request, "Permission denied.")
            return redirect("testcases:tags", project_key=project.key)
        form = TagForm(request.POST)
        if form.is_valid():
            tag = form.save(commit=False)
            tag.project = project
            try:
                tag.save()
                messages.success(request, f"Tag '{tag.name}' created.")
            except Exception:
                messages.error(request, "A tag with that name already exists in this project.")
            return redirect("testcases:tags", project_key=project.key)
    else:
        form = TagForm()

    return render(
        request,
        "testcases/tag_list.html",
        {
            "project": project,
            "current_project": project,
            "tags": tags,
            "form": form,
            "query": query,
        },
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
def tag_edit_view(request, project_key, pk):
    """Edit a project tag."""
    project = get_object_or_404(Project, key=project_key)
    tag = get_object_or_404(Tag, pk=pk, project=project)
    if request.method == "POST":
        form = TagForm(request.POST, instance=tag)
        if form.is_valid():
            form.save()
            messages.success(request, f"Tag '{tag.name}' updated.")
            return redirect("testcases:tags", project_key=project.key)
    else:
        form = TagForm(instance=tag)
    return render(
        request,
        "testcases/tag_edit.html",
        {"project": project, "current_project": project, "tag": tag, "form": form},
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
@require_POST
def tag_delete_view(request, project_key, pk):
    """Delete a project tag."""
    project = get_object_or_404(Project, key=project_key)
    tag = get_object_or_404(Tag, pk=pk, project=project)
    name = tag.name
    tag.delete()
    messages.info(request, f"Tag '{name}' deleted.")
    return redirect("testcases:tags", project_key=project.key)
