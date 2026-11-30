"""Project management views."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from core.permissions import ROLE_ADMIN, ROLE_QA_MANAGER, role_required
from .forms import ProjectForm, ProjectMemberForm
from .models import Project, ProjectMembership


@login_required
def project_list_view(request):
    """List all projects with search and status filter."""
    query = request.GET.get("q", "").strip()
    status_filter = request.GET.get("status", "active").strip()

    projects = Project.objects.select_related("created_by").annotate(
        member_count=Count("memberships", distinct=True),
        case_count=Count("test_cases", filter=Q(test_cases__is_archived=False), distinct=True),
        suite_count=Count("test_suites", filter=Q(test_suites__is_archived=False), distinct=True),
    )

    if status_filter in (Project.STATUS_ACTIVE, Project.STATUS_ARCHIVED):
        projects = projects.filter(status=status_filter)
    if query:
        projects = projects.filter(Q(name__icontains=query) | Q(key__icontains=query))

    paginator = Paginator(projects.order_by("name"), 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "projects/project_list.html",
        {
            "page_obj": page_obj,
            "query": query,
            "status_filter": status_filter,
        },
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
def project_create_view(request):
    """Create a new project."""
    if request.method == "POST":
        form = ProjectForm(request.POST)
        if form.is_valid():
            project = form.save(commit=False)
            project.created_by = request.user
            project.save()
            ProjectMembership.objects.get_or_create(
                project=project, user=request.user, defaults={"added_by": request.user}
            )
            try:
                from activity.services import log_activity

                log_activity(
                    user=request.user,
                    project=project,
                    action="project_created",
                    entity_type="Project",
                    entity_id=project.key,
                    description=f"Created project {project.name} ({project.key})",
                )
            except Exception:
                pass
            messages.success(request, f"Project '{project.name}' created.")
            return redirect("projects:detail", key=project.key)
    else:
        form = ProjectForm()
    return render(request, "projects/project_form.html", {"form": form, "is_create": True})


@login_required
def project_detail_view(request, key):
    """Project overview & dashboard."""
    project = get_object_or_404(Project.objects.select_related("created_by"), key=key)
    memberships = project.memberships.select_related("user", "user__profile").order_by("user__username")

    case_count = project.test_cases.filter(is_archived=False).count()
    suite_count = project.test_suites.filter(is_archived=False).count()

    # Execution & defect stats (guarded for incremental build)
    exec_count = 0
    latest_execution = None
    recent_failures = []
    open_defects_count = 0
    pass_pct = 0
    fail_pct = 0
    blocked_count = 0

    try:
        from executions.models import TestExecution, TestExecutionResult

        executions_qs = project.executions.order_by("-created_at")
        exec_count = executions_qs.count()
        latest_execution = executions_qs.first()
        if latest_execution:
            stats = latest_execution.get_stats()
            pass_pct = stats["pass_pct"]
            fail_pct = stats["fail_pct"]
            blocked_count = stats["blocked"]
        recent_failures = list(
            TestExecutionResult.objects.filter(execution__project=project, status="fail")
            .select_related("execution", "executed_by")
            .order_by("-executed_at")[:5]
        )
    except Exception:
        pass

    try:
        open_defects_count = project.defects.filter(status__in=["open", "in_progress", "reopened"]).count()
    except Exception:
        pass

    recent_activities = []
    try:
        recent_activities = list(project.activities.select_related("user")[:10])
    except Exception:
        pass

    return render(
        request,
        "projects/project_detail.html",
        {
            "current_project": project,
            "project": project,
            "memberships": memberships,
            "case_count": case_count,
            "suite_count": suite_count,
            "exec_count": exec_count,
            "latest_execution": latest_execution,
            "recent_failures": recent_failures,
            "open_defects_count": open_defects_count,
            "pass_pct": pass_pct,
            "fail_pct": fail_pct,
            "blocked_count": blocked_count,
            "recent_activities": recent_activities,
        },
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
def project_edit_view(request, key):
    """Edit project details."""
    project = get_object_or_404(Project, key=key)
    if request.method == "POST":
        form = ProjectForm(request.POST, instance=project)
        if form.is_valid():
            project = form.save()
            messages.success(request, f"Project '{project.name}' updated.")
            return redirect("projects:detail", key=project.key)
    else:
        form = ProjectForm(instance=project)
    return render(
        request,
        "projects/project_form.html",
        {"form": form, "project": project, "current_project": project, "is_create": False},
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
@require_POST
def project_archive_toggle_view(request, key):
    """Archive or unarchive a project."""
    project = get_object_or_404(Project, key=key)
    if project.status == Project.STATUS_ACTIVE:
        project.status = Project.STATUS_ARCHIVED
        msg = f"Project '{project.name}' archived."
    else:
        project.status = Project.STATUS_ACTIVE
        msg = f"Project '{project.name}' restored to active."
    project.save(update_fields=["status"])
    messages.success(request, msg)
    return redirect("projects:detail", key=project.key)


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
def project_members_view(request, key):
    """Manage project members."""
    project = get_object_or_404(Project, key=key)
    if request.method == "POST":
        form = ProjectMemberForm(request.POST)
        if form.is_valid():
            user = form.cleaned_data["user"]
            _, created = ProjectMembership.objects.get_or_create(
                project=project, user=user, defaults={"added_by": request.user}
            )
            if created:
                messages.success(request, f"Added {user.username} to {project.name}.")
            else:
                messages.info(request, f"{user.username} is already a member.")
            return redirect("projects:members", key=project.key)
    else:
        form = ProjectMemberForm()

    memberships = project.memberships.select_related("user", "user__profile", "added_by").order_by("user__username")
    return render(
        request,
        "projects/project_members.html",
        {
            "project": project,
            "current_project": project,
            "memberships": memberships,
            "form": form,
        },
    )


@role_required(ROLE_ADMIN, ROLE_QA_MANAGER)
@require_POST
def project_member_remove_view(request, key, user_id):
    """Remove a user from a project."""
    project = get_object_or_404(Project, key=key)
    ProjectMembership.objects.filter(project=project, user_id=user_id).delete()
    messages.info(request, "Member removed from project.")
    return redirect("projects:members", key=project.key)
