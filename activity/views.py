"""Activity log views."""

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from projects.models import Project
from .models import ActivityLog


@login_required
def activity_list_view(request, project_key=None):
    """View organization-wide or project-scoped activity logs."""
    project = get_object_or_404(Project, key=project_key) if project_key else None
    qs = ActivityLog.objects.select_related("user", "project")
    if project:
        qs = qs.filter(project=project)

    query = request.GET.get("q", "").strip()
    action = request.GET.get("action", "").strip()
    if query:
        qs = qs.filter(Q(description__icontains=query) | Q(entity_id__icontains=query))
    if action:
        qs = qs.filter(action=action)

    paginator = Paginator(qs.order_by("-timestamp"), 30)
    page_obj = paginator.get_page(request.GET.get("page"))

    actions = ActivityLog.objects.values_list("action", flat=True).distinct().order_by("action")

    return render(
        request,
        "activity/activity_list.html",
        {
            "project": project,
            "current_project": project,
            "page_obj": page_obj,
            "query": query,
            "action": action,
            "actions": actions,
        },
    )
