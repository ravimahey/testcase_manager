"""Organization settings views (Admin only)."""

from django.contrib import messages
from django.shortcuts import redirect, render
from core.permissions import ROLE_ADMIN, role_required
from .forms import OrganizationSettingsForm
from .models import OrganizationSettings


@role_required(ROLE_ADMIN)
def organization_settings_view(request):
    """View and update singleton organization settings."""
    org = OrganizationSettings.get_solo()
    if request.method == "POST":
        form = OrganizationSettingsForm(request.POST, request.FILES, instance=org)
        if form.is_valid():
            form.save()
            messages.success(request, "Organization settings updated.")
            return redirect("organization:settings")
    else:
        form = OrganizationSettingsForm(instance=org)
    return render(request, "organization/settings.html", {"form": form, "org": org})
