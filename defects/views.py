"""Defect management views."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from activity.services import log_activity
from core.permissions import ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_TESTER, role_required
from executions.models import TestExecution, TestExecutionResult
from projects.models import Project
from testcases.models import TestCase
from .forms import DefectAttachmentForm, DefectForm
from .models import Defect


@login_required
def defect_list_view(request, project_key=None):
    """List, search, and filter defects."""
    project = get_object_or_404(Project, key=project_key) if project_key else None
    qs = Defect.objects.select_related("project", "test_case", "execution", "assigned_to", "reported_by")
    if project:
        qs = qs.filter(project=project)

    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    severity = request.GET.get("severity", "").strip()

    if query:
        qs = qs.filter(Q(defect_id__icontains=query) | Q(title__icontains=query))
    if status:
        qs = qs.filter(status=status)
    if severity:
        qs = qs.filter(severity=severity)

    paginator = Paginator(qs.order_by("-created_at"), 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "defects/defect_list.html",
        {
            "project": project,
            "current_project": project,
            "page_obj": page_obj,
            "query": query,
            "status": status,
            "severity": severity,
            "status_choices": Defect.STATUS_CHOICES,
            "severity_choices": Defect.SEVERITY_CHOICES,
        },
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_TESTER)
def defect_create_view(request, project_key=None):
    """Report a new defect, optionally pre-linked from a failed execution result."""
    project = get_object_or_404(Project, key=project_key) if project_key else None
    if not project and request.GET.get("project"):
        project = Project.objects.filter(key=request.GET.get("project")).first()
    if not project and not request.POST.get("project"):
        project = Project.objects.filter(status=Project.STATUS_ACTIVE).first()

    initial = {}
    exec_result = None
    if request.GET.get("result"):
        exec_result = TestExecutionResult.objects.select_related("execution", "test_case").filter(
            pk=request.GET.get("result")
        ).first()
        if exec_result:
            project = exec_result.execution.project
            initial["execution"] = exec_result.execution
            initial["test_case"] = exec_result.test_case
            initial["title"] = f"[{exec_result.case_id_snapshot}] {exec_result.title_snapshot} failed"
            if exec_result.actual_result:
                initial["description"] = f"Actual Result:\n{exec_result.actual_result}"
    else:
        if request.GET.get("execution"):
            ex = TestExecution.objects.filter(pk=request.GET.get("execution")).first()
            if ex:
                project = ex.project
                initial["execution"] = ex
        if request.GET.get("case"):
            tc = TestCase.objects.filter(pk=request.GET.get("case")).first()
            if tc:
                project = tc.project
                initial["test_case"] = tc

    if request.method == "POST":
        form = DefectForm(request.POST, project=project)
        if form.is_valid():
            defect = form.save(commit=False)
            defect.reported_by = request.user
            if exec_result:
                defect.execution_result = exec_result
            elif request.POST.get("execution_result_id"):
                defect.execution_result_id = request.POST.get("execution_result_id")
            defect.save()

            if request.FILES.get("attachment"):
                att_form = DefectAttachmentForm({}, {"file": request.FILES["attachment"]})
                if att_form.is_valid():
                    att = att_form.save(commit=False)
                    att.defect = defect
                    att.original_filename = request.FILES["attachment"].name
                    att.file_size = request.FILES["attachment"].size
                    att.uploaded_by = request.user
                    att.save()

            log_activity(
                user=request.user,
                project=defect.project,
                action="defect_reported",
                entity_type="Defect",
                entity_id=defect.defect_id,
                description=f"Reported defect {defect.defect_id}: {defect.title}",
            )
            messages.success(request, f"Defect {defect.defect_id} reported.")
            return redirect("defects:detail", pk=defect.pk)
    else:
        form = DefectForm(project=project, initial=initial)

    return render(
        request,
        "defects/defect_form.html",
        {
            "form": form,
            "project": project,
            "current_project": project,
            "exec_result": exec_result,
            "is_create": True,
        },
    )


@login_required
def defect_detail_view(request, pk):
    """View defect details, attachments, and quick status updates."""
    defect = get_object_or_404(
        Defect.objects.select_related(
            "project", "test_case", "execution", "execution_result", "assigned_to", "reported_by"
        ).prefetch_related("attachments"),
        pk=pk,
    )
    attachment_form = DefectAttachmentForm()
    return render(
        request,
        "defects/defect_detail.html",
        {
            "defect": defect,
            "project": defect.project,
            "current_project": defect.project,
            "attachment_form": attachment_form,
            "status_choices": Defect.STATUS_CHOICES,
        },
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_TESTER)
def defect_edit_view(request, pk):
    """Edit a defect."""
    defect = get_object_or_404(Defect, pk=pk)
    if request.method == "POST":
        form = DefectForm(request.POST, instance=defect, project=defect.project)
        if form.is_valid():
            defect = form.save()
            messages.success(request, f"Defect {defect.defect_id} updated.")
            return redirect("defects:detail", pk=defect.pk)
    else:
        form = DefectForm(instance=defect, project=defect.project)
    return render(
        request,
        "defects/defect_form.html",
        {"form": form, "defect": defect, "project": defect.project, "current_project": defect.project, "is_create": False},
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_TESTER)
@require_POST
def defect_upload_attachment_view(request, pk):
    """Upload an attachment to a defect."""
    defect = get_object_or_404(Defect, pk=pk)
    form = DefectAttachmentForm(request.POST, request.FILES)
    if form.is_valid():
        att = form.save(commit=False)
        att.defect = defect
        att.original_filename = request.FILES["file"].name
        att.file_size = request.FILES["file"].size
        att.uploaded_by = request.user
        att.save()
        messages.success(request, f"Attached '{att.original_filename}'.")
    else:
        for err in form.errors.get("file", []):
            messages.error(request, err)
    return redirect("defects:detail", pk=defect.pk)


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_TESTER)
@require_POST
def defect_status_update_view(request, pk):
    """Quick status update from defect detail page."""
    defect = get_object_or_404(Defect, pk=pk)
    new_status = request.POST.get("status")
    if new_status in dict(Defect.STATUS_CHOICES):
        defect.status = new_status
        defect.save(update_fields=["status", "updated_at"])
        messages.success(request, f"Status updated to {defect.get_status_display()}.")
    return redirect("defects:detail", pk=defect.pk)
