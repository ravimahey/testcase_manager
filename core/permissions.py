"""Centralized role-based access control (RBAC) helpers, decorators, and mixins."""

from functools import wraps
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

ROLE_ADMIN = "admin"
ROLE_QA_MANAGER = "qa_manager"
ROLE_TESTER = "tester"
ROLE_VIEWER = "viewer"

ROLE_CHOICES = [
    (ROLE_ADMIN, "Admin"),
    (ROLE_QA_MANAGER, "QA Manager"),
    (ROLE_TESTER, "Tester"),
    (ROLE_VIEWER, "Viewer"),
]


def get_user_role(user):
    """Return the effective role string for a user."""
    if not user or not user.is_authenticated:
        return None
    if user.is_superuser:
        return ROLE_ADMIN
    profile = getattr(user, "profile", None)
    if profile:
        return profile.role
    return ROLE_VIEWER


def has_role(user, *roles):
    """Return True if user is authenticated and has one of the specified roles."""
    if not user or not user.is_authenticated or not user.is_active:
        return False
    return get_user_role(user) in roles


def is_admin(user):
    return has_role(user, ROLE_ADMIN)


def can_manage_org_settings(user):
    return has_role(user, ROLE_ADMIN)


def can_manage_users(user):
    return has_role(user, ROLE_ADMIN)


def can_manage_projects(user):
    return has_role(user, ROLE_ADMIN, ROLE_QA_MANAGER)


def can_manage_testcases(user):
    return has_role(user, ROLE_ADMIN, ROLE_QA_MANAGER)


def can_manage_suites(user):
    return has_role(user, ROLE_ADMIN, ROLE_QA_MANAGER)


def can_execute_tests(user):
    return has_role(user, ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_TESTER)


def can_report_defects(user):
    return has_role(user, ROLE_ADMIN, ROLE_QA_MANAGER, ROLE_TESTER)


def can_delete_execution_history(user):
    return has_role(user, ROLE_ADMIN)


def role_required(*roles):
    """Decorator requiring the user to be logged in and hold one of the given roles."""

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect("accounts:login")
            if not has_role(request.user, *roles):
                raise PermissionDenied("You do not have permission to perform this action.")
            return view_func(request, *args, **kwargs)

        return _wrapped

    return decorator


class RoleRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """CBV mixin requiring the user to hold one of `allowed_roles`."""

    allowed_roles = ()

    def test_func(self):
        return has_role(self.request.user, *self.allowed_roles)
