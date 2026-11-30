"""Organization dashboard with lightweight aggregated analytics for Chart.js."""

import json
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import render
from activity.models import ActivityLog
from defects.models import Defect
from executions.models import TestExecution, TestExecutionResult
from projects.models import Project
from testcases.models import TestCase
from testsuites.models import TestSuite

User = get_user_model()


@login_required
def home_view(request):
    """Organization overview dashboard."""
    total_projects = Project.objects.count()
    active_projects = Project.objects.filter(status=Project.STATUS_ACTIVE).count()
    total_cases = TestCase.objects.filter(is_archived=False).count()
    total_suites = TestSuite.objects.filter(is_archived=False).count()
    total_executions = TestExecution.objects.count()
    total_users = User.objects.filter(is_active=True).count()
    open_defects = Defect.objects.filter(
        status__in=[Defect.STATUS_OPEN, Defect.STATUS_IN_PROGRESS, Defect.STATUS_REOPENED]
    ).count()

    # Aggregated execution result counts (single query)
    result_agg = TestExecutionResult.objects.aggregate(
        passed=Count("id", filter=Q(status=TestExecutionResult.STATUS_PASS)),
        failed=Count("id", filter=Q(status=TestExecutionResult.STATUS_FAIL)),
        blocked=Count("id", filter=Q(status=TestExecutionResult.STATUS_BLOCKED)),
        skipped=Count("id", filter=Q(status=TestExecutionResult.STATUS_SKIPPED)),
        not_run=Count("id", filter=Q(status=TestExecutionResult.STATUS_NOT_RUN)),
    )

    # Aggregated defect status counts (single query)
    defect_agg = Defect.objects.aggregate(
        open=Count("id", filter=Q(status=Defect.STATUS_OPEN)),
        in_progress=Count("id", filter=Q(status=Defect.STATUS_IN_PROGRESS)),
        resolved=Count("id", filter=Q(status=Defect.STATUS_RESOLVED)),
        closed=Count("id", filter=Q(status=Defect.STATUS_CLOSED)),
        reopened=Count("id", filter=Q(status=Defect.STATUS_REOPENED)),
    )

    recent_executions = TestExecution.objects.select_related("project", "started_by").order_by("-created_at")[:6]
    for ex in recent_executions:
        ex.stats = ex.get_stats()

    recent_activities = ActivityLog.objects.select_related("user", "project")[:10]

    return render(
        request,
        "dashboard/home.html",
        {
            "total_projects": total_projects,
            "active_projects": active_projects,
            "total_cases": total_cases,
            "total_suites": total_suites,
            "total_executions": total_executions,
            "total_users": total_users,
            "open_defects": open_defects,
            "result_chart_json": json.dumps([
                result_agg["passed"],
                result_agg["failed"],
                result_agg["blocked"],
                result_agg["skipped"],
                result_agg["not_run"],
            ]),
            "defect_chart_json": json.dumps([
                defect_agg["open"],
                defect_agg["in_progress"],
                defect_agg["reopened"],
                defect_agg["resolved"],
                defect_agg["closed"],
            ]),
            "recent_executions": recent_executions,
            "recent_activities": recent_activities,
        },
    )
