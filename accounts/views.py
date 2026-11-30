"""Authentication, profile, invitation, and user administration views."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import (
    LoginView,
    LogoutView,
    PasswordChangeView,
    PasswordResetCompleteView,
    PasswordResetConfirmView,
    PasswordResetDoneView,
    PasswordResetView,
)
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST
from core.permissions import ROLE_ADMIN, role_required
from .forms import (
    AcceptInvitationForm,
    InviteUserForm,
    LoginForm,
    ProfileForm,
    UserRoleForm,
)
from .models import Invitation, UserProfile

User = get_user_model()


class CustomLoginView(LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


class CustomLogoutView(LogoutView):
    next_page = reverse_lazy("accounts:login")


class CustomPasswordChangeView(PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("accounts:profile")

    def form_valid(self, form):
        messages.success(self.request, "Your password has been updated.")
        return super().form_valid(form)


class CustomPasswordResetView(PasswordResetView):
    template_name = "accounts/password_reset.html"
    email_template_name = "accounts/password_reset_email.txt"
    success_url = reverse_lazy("accounts:password_reset_done")


class CustomPasswordResetDoneView(PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class CustomPasswordResetConfirmView(PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    success_url = reverse_lazy("accounts:password_reset_complete")


class CustomPasswordResetCompleteView(PasswordResetCompleteView):
    template_name = "accounts/password_reset_complete.html"


@login_required
def profile_view(request):
    """View and edit current user's profile and theme preference."""
    profile, _ = UserProfile.objects.get_or_create(user=request.user)
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Profile updated successfully.")
            return redirect("accounts:profile")
    else:
        form = ProfileForm(instance=profile)
    return render(request, "accounts/profile.html", {"form": form, "profile": profile})


@role_required(ROLE_ADMIN)
def user_list_view(request):
    """Admin user directory, role management, and pending invitations."""
    query = request.GET.get("q", "").strip()
    role_filter = request.GET.get("role", "").strip()

    users = User.objects.select_related("profile").order_by("username")
    if query:
        users = users.filter(
            Q(username__icontains=query)
            | Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
        )
    if role_filter:
        users = users.filter(profile__role=role_filter)

    invitations = Invitation.objects.select_related("invited_by").filter(
        accepted_at__isnull=True, is_revoked=False
    )
    invite_form = InviteUserForm()

    return render(
        request,
        "accounts/user_list.html",
        {
            "users": users,
            "invitations": invitations,
            "invite_form": invite_form,
            "query": query,
            "role_filter": role_filter,
        },
    )


@role_required(ROLE_ADMIN)
@require_POST
def invite_user_view(request):
    """Create a 48-hour invitation token and send an invitation email."""
    form = InviteUserForm(request.POST)
    if form.is_valid():
        invitation = form.save(commit=False)
        invitation.invited_by = request.user
        invitation.save()

        invite_path = reverse("accounts:accept_invitation", kwargs={"token": invitation.token})
        invite_url = request.build_absolute_uri(invite_path)

        send_mail(
            subject="You are invited to the Test Management Platform",
            message=(
                f"Hello,\n\n"
                f"You have been invited as {invitation.get_role_display()}.\n"
                f"Activate your account within 48 hours using this link:\n{invite_url}\n"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[invitation.email],
            fail_silently=True,
        )

        # Log activity if activity app is ready
        try:
            from activity.services import log_activity

            log_activity(
                user=request.user,
                action="user_invited",
                entity_type="Invitation",
                entity_id=str(invitation.pk),
                description=f"Invited {invitation.email} as {invitation.get_role_display()}",
            )
        except Exception:
            pass

        messages.success(
            request,
            f"Invitation created for {invitation.email}. Share link: {invite_url}",
        )
    else:
        for field, errs in form.errors.items():
            for err in errs:
                messages.error(request, f"{field}: {err}")
    return redirect("accounts:user_list")


@role_required(ROLE_ADMIN)
@require_POST
def revoke_invitation_view(request, pk):
    """Revoke a pending invitation."""
    invitation = get_object_or_404(Invitation, pk=pk)
    invitation.is_revoked = True
    invitation.save(update_fields=["is_revoked"])
    messages.info(request, f"Invitation for {invitation.email} has been revoked.")
    return redirect("accounts:user_list")


@ensure_csrf_cookie
def accept_invitation_view(request, token):
    """Public endpoint for invited users to set credentials and join the organization."""
    invitation = get_object_or_404(Invitation, token=token)
    if not invitation.is_valid:
        return render(
            request,
            "accounts/invitation_invalid.html",
            {"invitation": invitation},
            status=400,
        )

    if request.method == "POST":
        form = AcceptInvitationForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                user = User.objects.create_user(
                    username=form.cleaned_data["username"],
                    email=invitation.email,
                    password=form.cleaned_data["password"],
                    first_name=form.cleaned_data["first_name"],
                    last_name=form.cleaned_data["last_name"],
                    is_active=True,
                )
                profile, _ = UserProfile.objects.get_or_create(user=user)
                profile.role = invitation.role
                profile.save(update_fields=["role"])

                invitation.accepted_at = timezone.now()
                invitation.save(update_fields=["accepted_at"])

            try:
                from activity.services import log_activity

                log_activity(
                    user=user,
                    action="user_activated",
                    entity_type="User",
                    entity_id=str(user.pk),
                    description=f"User {user.username} accepted invitation as {profile.get_role_display()}",
                )
            except Exception:
                pass

            login(request, user)
            messages.success(request, "Welcome! Your account is now active.")
            return redirect("dashboard:home")
    else:
        suggested_username = invitation.email.split("@")[0]
        form = AcceptInvitationForm(initial={"username": suggested_username})

    return render(
        request,
        "accounts/accept_invitation.html",
        {"form": form, "invitation": invitation},
    )


@role_required(ROLE_ADMIN)
@require_POST
def update_user_role_view(request, pk):
    """Update a user's organization role."""
    target_user = get_object_or_404(User, pk=pk)
    if target_user == request.user:
        messages.error(request, "You cannot change your own role.")
        return redirect("accounts:user_list")

    form = UserRoleForm(request.POST)
    if form.is_valid():
        profile, _ = UserProfile.objects.get_or_create(user=target_user)
        profile.role = form.cleaned_data["role"]
        profile.save(update_fields=["role"])
        messages.success(
            request,
            f"Updated {target_user.username}'s role to {profile.get_role_display()}.",
        )
    return redirect("accounts:user_list")


@role_required(ROLE_ADMIN)
@require_POST
def toggle_user_active_view(request, pk):
    """Activate or deactivate a user account."""
    target_user = get_object_or_404(User, pk=pk)
    if target_user == request.user:
        messages.error(request, "You cannot deactivate your own account.")
        return redirect("accounts:user_list")

    target_user.is_active = not target_user.is_active
    target_user.save(update_fields=["is_active"])
    state = "activated" if target_user.is_active else "deactivated"
    messages.success(request, f"User {target_user.username} has been {state}.")
    return redirect("accounts:user_list")
