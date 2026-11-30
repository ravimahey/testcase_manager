from django.urls import path
from . import views

app_name = "projects"

urlpatterns = [
    path("", views.project_list_view, name="list"),
    path("create/", views.project_create_view, name="create"),
    path("<str:key>/", views.project_detail_view, name="detail"),
    path("<str:key>/edit/", views.project_edit_view, name="edit"),
    path("<str:key>/archive/", views.project_archive_toggle_view, name="archive_toggle"),
    path("<str:key>/members/", views.project_members_view, name="members"),
    path("<str:key>/members/<int:user_id>/remove/", views.project_member_remove_view, name="member_remove"),
]
