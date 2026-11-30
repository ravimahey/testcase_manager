"""Context processor injecting organization settings, role permissions, and active projects."""

from django.db.utils import OperationalError, ProgrammingError
from core.permissions import (
    can_delete_execution_history,
    can_execute_tests,
    can_manage_org_settings,
    can_manage_projects,
    can_manage_suites,
    can_manage_testcases,
    can_manage_users,
    can_report_defects,
    get_user_role,
)
from .models import OrganizationSettings


def organization_context(request):
    """Provide org_settings, permission flags, and project selector items to all templates."""
    try:
        org_settings = OrganizationSettings.get_solo()
    except (OperationalError, ProgrammingError):
        org_settings = None

    user = getattr(request, "user", None)
    nav_projects = []
    if user and user.is_authenticated:
        try:
            from projects.models import Project

            nav_projects = list(Project.objects.filter(status="active").order_by("name")[:20])
        except (ImportError, OperationalError, ProgrammingError):
            nav_projects = []

    return {
        "org_settings": org_settings,
        "user_role": get_user_role(user),
        "nav_projects": nav_projects,
        "perm_can_manage_org": can_manage_org_settings(user),
        "perm_can_manage_users": can_manage_users(user),
        "perm_can_manage_projects": can_manage_projects(user),
        "perm_can_manage_testcases": can_manage_testcases(user),
        "perm_can_manage_suites": can_manage_suites(user),
        "perm_can_execute_tests": can_execute_tests(user),
        "perm_can_report_defects": can_report_defects(user),
        "perm_can_delete_executions": can_delete_execution_history(user),
    }
