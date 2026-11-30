"""TestSuite management views."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Max, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from core.permissions import ROLE_ADMIN, ROLE_QA_MANAGER, role_required
from projects.models import Project
from testcases.models import Tag, TestCase
from .forms import TestSuiteForm
from .models import TestSuite, TestSuiteCase


@login_required
def testsuite_list_view(request, project_key=None):
    """List, search, and filter test suites."""
    project = get_object_or_404(Project, key=project_key) if project_key else None
    qs = TestSuite.objects.select_related("project", "created_by").prefetch_related("tags").annotate(
        case_count=Count("suite_cases", distinct=True)
    )
    if project:
        qs = qs.filter(project=project)

    show_archived = request.GET.get("archived") == "1"
    qs = qs.filter(is_archived=show_archived)

    query = request.GET.get("q", "").strip()
    suite_type = request.GET.get("type", "").strip()
    tag_id = request.GET.get("tag", "").strip()

    if query:
        qs = qs.filter(Q(suite_id__icontains=query) | Q(name__icontains=query))
    if suite_type:
        qs = qs.filter(suite_type=suite_type)
    if tag_id:
        qs = qs.filter(tags__id=tag_id)

    paginator = Paginator(qs.distinct().order_by("-created_at"), 20)
    page_obj = paginator.get_page(request.GET.get("page"))
    tags = Tag.objects.filter(project=project) if project else Tag.objects.all()

    return render(
        request,
        "testsuites/testsuite_list.html",
        {
            "project": project,
            "current_project": project,
            "page_obj": page_obj,
            "tags": tags,
            "query": query,
            "suite_type": suite_type,
            "tag_id": tag_id,
            "show_archived": show_archived,
            "type_choices": TestSuite.SUITE_TYPE_CHOICES,
        },
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
def testsuite_create_view(request, project_key=None):
    """Create a new test suite."""
    project = get_object_or_404(Project, key=project_key) if project_key else None
    if not project:
        pid = request.POST.get("project") or request.GET.get("project")
        project = Project.objects.filter(pk=pid).first() if pid else Project.objects.filter(status="active").first()

    if request.method == "POST":
        form = TestSuiteForm(request.POST, project=project)
        if form.is_valid():
            suite = form.save(commit=False)
            suite.created_by = request.user
            suite.save()
            form.save_m2m()
            try:
                from activity.services import log_activity

                log_activity(
                    user=request.user,
                    project=suite.project,
                    action="testsuite_created",
                    entity_type="TestSuite",
                    entity_id=suite.suite_id,
                    description=f"Created test suite {suite.suite_id}: {suite.name}",
                )
            except Exception:
                pass
            messages.success(request, f"Test suite {suite.suite_id} created.")
            return redirect("testsuites:detail", pk=suite.pk)
    else:
        form = TestSuiteForm(project=project)

    return render(
        request,
        "testsuites/testsuite_form.html",
        {"form": form, "project": project, "current_project": project, "is_create": True},
    )


@login_required
def testsuite_detail_view(request, pk):
    """View suite details, ordered test cases, available cases to add, and execution history."""
    suite = get_object_or_404(
        TestSuite.objects.select_related("project", "created_by").prefetch_related("tags"),
        pk=pk,
    )
    suite_cases = suite.suite_cases.select_related("test_case", "test_case__assigned_to").order_by("order", "id")
    assigned_ids = list(suite_cases.values_list("test_case_id", flat=True))
    available_cases = (
        TestCase.objects.filter(project=suite.project, is_archived=False)
        .exclude(pk__in=assigned_ids)
        .order_by("case_id")
    )

    past_executions = []
    try:
        past_executions = list(suite.executions.select_related("started_by").order_by("-created_at")[:10])
    except Exception:
        pass

    return render(
        request,
        "testsuites/testsuite_detail.html",
        {
            "suite": suite,
            "project": suite.project,
            "current_project": suite.project,
            "suite_cases": suite_cases,
            "available_cases": available_cases,
            "past_executions": past_executions,
        },
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
def testsuite_edit_view(request, pk):
    """Edit suite metadata."""
    suite = get_object_or_404(TestSuite, pk=pk)
    if request.method == "POST":
        form = TestSuiteForm(request.POST, instance=suite, project=suite.project)
        if form.is_valid():
            form.save()
            messages.success(request, f"Test suite {suite.suite_id} updated.")
            return redirect("testsuites:detail", pk=suite.pk)
    else:
        form = TestSuiteForm(instance=suite, project=suite.project)
    return render(
        request,
        "testsuites/testsuite_form.html",
        {"form": form, "suite": suite, "project": suite.project, "current_project": suite.project, "is_create": False},
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
@require_POST
def testsuite_duplicate_view(request, pk):
    """Duplicate a suite while reusing the exact same TestCase records (no case duplication)."""
    orig = get_object_or_404(TestSuite.objects.prefetch_related("tags", "suite_cases"), pk=pk)
    with transaction.atomic():
        copy = TestSuite.objects.create(
            project=orig.project,
            name=f"{orig.name} (Copy)",
            description=orig.description,
            suite_type=orig.suite_type,
            created_by=request.user,
        )
        copy.tags.set(orig.tags.all())
        for sc in orig.suite_cases.order_by("order", "id"):
            TestSuiteCase.objects.create(suite=copy, test_case=sc.test_case, order=sc.order)
    messages.success(request, f"Duplicated suite as {copy.suite_id}.")
    return redirect("testsuites:detail", pk=copy.pk)


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
@require_POST
def testsuite_archive_view(request, pk):
    """Archive or restore a test suite."""
    suite = get_object_or_404(TestSuite, pk=pk)
    suite.is_archived = not suite.is_archived
    suite.save(update_fields=["is_archived"])
    state = "archived" if suite.is_archived else "restored"
    messages.success(request, f"Test suite {suite.suite_id} {state}.")
    return redirect("testsuites:project_list", project_key=suite.project.key)


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
@require_POST
def testsuite_add_cases_view(request, pk):
    """Add selected existing test cases to a suite."""
    suite = get_object_or_404(TestSuite, pk=pk)
    case_ids = request.POST.getlist("case_ids")
    if case_ids:
        max_order = suite.suite_cases.aggregate(m=Max("order"))["m"] or 0
        cases = TestCase.objects.filter(pk__in=case_ids, project=suite.project)
        added = 0
        for tc in cases:
            max_order += 1
            _, created = TestSuiteCase.objects.get_or_create(
                suite=suite, test_case=tc, defaults={"order": max_order}
            )
            if created:
                added += 1
        messages.success(request, f"Added {added} test case(s) to {suite.suite_id}.")
    return redirect("testsuites:detail", pk=suite.pk)


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
@require_POST
def testsuite_remove_case_view(request, pk, case_pk):
    """Remove a test case from a suite (does not delete the TestCase)."""
    suite = get_object_or_404(TestSuite, pk=pk)
    TestSuiteCase.objects.filter(suite=suite, test_case_id=case_pk).delete()
    for idx, sc in enumerate(suite.suite_cases.order_by("order", "id"), start=1):
        if sc.order != idx:
            sc.order = idx
            sc.save(update_fields=["order"])
    messages.info(request, "Test case removed from suite.")
    return redirect("testsuites:detail", pk=suite.pk)


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
@require_POST
def testsuite_reorder_case_view(request, pk, case_pk, direction):
    """Move a test case up or down within a suite."""
    suite = get_object_or_404(TestSuite, pk=pk)
    items = list(suite.suite_cases.order_by("order", "id"))
    idx = next((i for i, item in enumerate(items) if item.test_case_id == case_pk), None)
    if idx is not None:
        if direction == "up" and idx > 0:
            items[idx], items[idx - 1] = items[idx - 1], items[idx]
        elif direction == "down" and idx < len(items) - 1:
            items[idx], items[idx + 1] = items[idx + 1], items[idx]
        with transaction.atomic():
            for pos, item in enumerate(items, start=1):
                if item.order != pos:
                    item.order = pos
                    item.save(update_fields=["order"])
    return redirect("testsuites:detail", pk=suite.pk)
