"""Core views: health check and global search."""

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import connection
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render

User = get_user_model()


def health_check(request):
    """Lightweight health check endpoint for Docker/load balancers."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return JsonResponse({"status": "ok", "database": "ok"})
    except Exception as exc:
        return JsonResponse({"status": "error", "detail": str(exc)}, status=503)


@login_required
def global_search(request):
    """Global search across projects, test cases, suites, executions, defects, tags, and users."""
    query = request.GET.get("q", "").strip()
    results = {
        "projects": [],
        "testcases": [],
        "testsuites": [],
        "executions": [],
        "defects": [],
        "tags": [],
        "users": [],
    }
    if query:
        from defects.models import Defect
        from executions.models import TestExecution
        from projects.models import Project
        from testcases.models import Tag, TestCase
        from testsuites.models import TestSuite

        results["projects"] = Project.objects.filter(Q(name__icontains=query) | Q(key__icontains=query))[:10]
        results["testcases"] = TestCase.objects.select_related("project").filter(
            Q(case_id__icontains=query) | Q(title__icontains=query)
        )[:15]
        results["testsuites"] = TestSuite.objects.select_related("project").filter(
            Q(suite_id__icontains=query) | Q(name__icontains=query)
        )[:10]
        results["executions"] = TestExecution.objects.select_related("project").filter(
            Q(execution_id__icontains=query) | Q(name__icontains=query)
        )[:10]
        results["defects"] = Defect.objects.select_related("project").filter(
            Q(defect_id__icontains=query) | Q(title__icontains=query)
        )[:10]
        results["tags"] = Tag.objects.select_related("project").filter(name__icontains=query)[:10]
        results["users"] = User.objects.filter(
            Q(username__icontains=query) | Q(email__icontains=query) | Q(first_name__icontains=query)
        )[:10]

    return render(request, "core/search_results.html", {"query": query, "results": results})
