"""Root URL configuration."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("dashboard.urls")),
    path("", include("core.urls")),
    path("accounts/", include("accounts.urls")),
    path("settings/", include("organization.urls")),
    path("projects/", include("projects.urls")),
    path("testcases/", include("testcases.urls")),
    path("testsuites/", include("testsuites.urls")),
    path("executions/", include("executions.urls")),
    path("defects/", include("defects.urls")),
    path("activity/", include("activity.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
