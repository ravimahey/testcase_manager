"""Test Execution and Test Runner views."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from core.permissions import (
    ROLE_ADMIN,
    ROLE_QA_MANAGER,
    ROLE_TESTER,
    role_required,
)
from projects.models import Project
from testsuites.models import TestSuite
from .forms import ExecutionAttachmentForm, TestExecutionCreateForm, TestExecutionResultForm
from .models import ExecutionAttachment, TestExecution, TestExecutionResult
from .services import create_execution_with_snapshots


@login_required
def execution_list_view(request, project_key=None):
    """List test executions with status/environment/search filters."""
    project = get_object_or_404(Project, key=project_key) if project_key else None
    qs = TestExecution.objects.select_related("project", "started_by").prefetch_related("suites", "assigned_users")
    if project:
        qs = qs.filter(project=project)

    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    env = request.GET.get("env", "").strip()

    if query:
        qs = qs.filter(Q(execution_id__icontains=query) | Q(name__icontains=query))
    if status:
        qs = qs.filter(status=status)
    if env:
        qs = qs.filter(environment__icontains=env)

    paginator = Paginator(qs.order_by("-created_at"), 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    # Attach lightweight stats per execution on current page
    for ex in page_obj:
        ex.stats = ex.get_stats()

    return render(
        request,
        "executions/execution_list.html",
        {
            "project": project,
            "current_project": project,
            "page_obj": page_obj,
            "query": query,
            "status": status,
            "env": env,
            "status_choices": TestExecution.STATUS_CHOICES,
        },
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_TESTER)
def execution_create_view(request, project_key=None):
    """Create and start a new test execution from selected suites."""
    project = get_object_or_404(Project, key=project_key) if project_key else None
    if not project and request.GET.get("project"):
        project = Project.objects.filter(key=request.GET.get("project")).first()
    if not project and not request.POST.get("project"):
        project = Project.objects.filter(status=Project.STATUS_ACTIVE).first()

    initial = {}
    if request.GET.get("suite"):
        suite = TestSuite.objects.filter(pk=request.GET.get("suite")).first()
        if suite:
            project = suite.project
            initial["suites"] = [suite.pk]
            initial["name"] = f"{suite.name} Run"

    if request.method == "POST":
        form = TestExecutionCreateForm(request.POST, project=project)
        if form.is_valid():
            execution = create_execution_with_snapshots(
                project=form.cleaned_data["project"],
                name=form.cleaned_data["name"],
                suites=form.cleaned_data["suites"],
                assigned_users=form.cleaned_data["assigned_users"],
                environment=form.cleaned_data["environment"],
                priority=form.cleaned_data["priority"],
                notes=form.cleaned_data["notes"],
                started_by=request.user,
            )
            try:
                from activity.services import log_activity

                log_activity(
                    user=request.user,
                    project=execution.project,
                    action="execution_started",
                    entity_type="TestExecution",
                    entity_id=execution.execution_id,
                    description=f"Started execution {execution.execution_id}: {execution.name}",
                )
            except Exception:
                pass
            messages.success(request, f"Execution {execution.execution_id} started.")
            return redirect("executions:runner", pk=execution.pk)
    else:
        form = TestExecutionCreateForm(project=project, initial=initial)

    return render(
        request,
        "executions/execution_create.html",
        {"form": form, "project": project, "current_project": project},
    )


@login_required
def execution_runner_view(request, pk):
    """Focused test runner interface with left case list and main execution panel."""
    execution = get_object_or_404(
        TestExecution.objects.select_related("project", "started_by").prefetch_related("suites", "assigned_users"),
        pk=pk,
    )
    results = list(
        execution.results.select_related("executed_by")
        .prefetch_related("attachments")
        .order_by("order", "id")
    )
    stats = execution.get_stats()

    selected_id = request.GET.get("result")
    current_result = None
    if selected_id:
        current_result = next((r for r in results if str(r.pk) == str(selected_id)), None)
    if not current_result and results:
        current_result = next((r for r in results if r.status == TestExecutionResult.STATUS_NOT_RUN), results[0])

    prev_result = None
    next_result = None
    if current_result:
        idx = results.index(current_result)
        if idx > 0:
            prev_result = results[idx - 1]
        if idx < len(results) - 1:
            next_result = results[idx + 1]

    result_form = TestExecutionResultForm(instance=current_result) if current_result else None
    attachment_form = ExecutionAttachmentForm()

    return render(
        request,
        "executions/execution_runner.html",
        {
            "execution": execution,
            "project": execution.project,
            "current_project": execution.project,
            "results": results,
            "current_result": current_result,
            "prev_result": prev_result,
            "next_result": next_result,
            "stats": stats,
            "result_form": result_form,
            "attachment_form": attachment_form,
        },
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_TESTER)
@require_POST
def execution_update_result_view(request, pk, result_pk):
    """Update a single test case result (Pass/Fail/Blocked/Skipped/Not Run) inside an execution."""
    execution = get_object_or_404(TestExecution, pk=pk)
    if execution.status in (TestExecution.STATUS_COMPLETED, TestExecution.STATUS_ABORTED):
        messages.error(request, "Cannot modify results of a completed or aborted execution.")
        return redirect("executions:runner", pk=execution.pk)

    result = get_object_or_404(TestExecutionResult, pk=result_pk, execution=execution)
    new_status = request.POST.get("status", result.status)
    if new_status not in dict(TestExecutionResult.STATUS_CHOICES):
        new_status = result.status

    with transaction.atomic():
        result.status = new_status
        if "actual_result" in request.POST:
            result.actual_result = request.POST.get("actual_result", "")
        if "comment" in request.POST:
            result.comment = request.POST.get("comment", "")
        result.executed_by = request.user
        result.executed_at = timezone.now()
        result.save()

        if execution.status == TestExecution.STATUS_NOT_STARTED:
            execution.status = TestExecution.STATUS_IN_PROGRESS
            execution.started_at = execution.started_at or timezone.now()
            execution.save(update_fields=["status", "started_at"])

    if new_status in (TestExecutionResult.STATUS_PASS, TestExecutionResult.STATUS_FAIL):
        try:
            from activity.services import log_activity

            log_activity(
                user=request.user,
                project=execution.project,
                action=f"testcase_{new_status}ed",
                entity_type="TestExecutionResult",
                entity_id=f"{execution.execution_id}:{result.case_id_snapshot}",
                description=f"Marked {result.case_id_snapshot} as {result.get_status_display()} in {execution.execution_id}",
            )
        except Exception:
            pass

    next_pk = request.POST.get("next_result_pk") or result.pk
    return redirect(f"/executions/{execution.pk}/run/?result={next_pk}")


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_TESTER)
@require_POST
def execution_upload_attachment_view(request, pk, result_pk):
    """Upload screenshot/evidence attachment for a test execution result."""
    execution = get_object_or_404(TestExecution, pk=pk)
    result = get_object_or_404(TestExecutionResult, pk=result_pk, execution=execution)
    form = ExecutionAttachmentForm(request.POST, request.FILES)
    if form.is_valid():
        att = form.save(commit=False)
        att.execution_result = result
        att.original_filename = request.FILES["file"].name
        att.file_size = request.FILES["file"].size
        att.uploaded_by = request.user
        att.save()
        messages.success(request, f"Attached '{att.original_filename}'.")
    else:
        for err in form.errors.get("file", []):
            messages.error(request, err)
    return redirect(f"/executions/{execution.pk}/run/?result={result.pk}")


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_TESTER)
@require_POST
def execution_complete_view(request, pk):
    """Explicitly mark an execution as Completed or Aborted."""
    execution = get_object_or_404(TestExecution, pk=pk)
    action = request.POST.get("action", "complete")
    if action == "abort":
        execution.status = TestExecution.STATUS_ABORTED
        msg = f"Execution {execution.execution_id} aborted."
    else:
        execution.status = TestExecution.STATUS_COMPLETED
        msg = f"Execution {execution.execution_id} marked Completed."
    execution.completed_at = timezone.now()
    execution.save(update_fields=["status", "completed_at"])

    try:
        from activity.services import log_activity

        log_activity(
            user=request.user,
            project=execution.project,
            action="execution_completed",
            entity_type="TestExecution",
            entity_id=execution.execution_id,
            description=msg,
        )
    except Exception:
        pass
    messages.success(request, msg)
    return redirect("executions:runner", pk=execution.pk)


@role_required(ROLE_ADMIN)
@require_POST
def execution_delete_view(request, pk):
    """Admin-only permanent deletion of execution history."""
    execution = get_object_or_404(TestExecution, pk=pk)
    key = execution.project.key
    eid = execution.execution_id
    execution.delete()
    messages.info(request, f"Execution {eid} permanently deleted.")
    return redirect("executions:project_list", project_key=key)
