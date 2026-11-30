from django.urls import path
from . import views

app_name = "testcases"

urlpatterns = [
    path("", views.testcase_list_view, name="list"),
    path("create/", views.testcase_create_view, name="create"),
    path("bulk/", views.testcase_bulk_action_view, name="bulk_action"),
    path("project/<str:project_key>/", views.testcase_list_view, name="project_list"),
    path("project/<str:project_key>/create/", views.testcase_create_view, name="project_create"),
    path("project/<str:project_key>/tags/", views.tag_list_view, name="tags"),
    path("project/<str:project_key>/tags/<int:pk>/edit/", views.tag_edit_view, name="tag_edit"),
    path("project/<str:project_key>/tags/<int:pk>/delete/", views.tag_delete_view, name="tag_delete"),
    path("<int:pk>/", views.testcase_detail_view, name="detail"),
    path("<int:pk>/edit/", views.testcase_edit_view, name="edit"),
    path("<int:pk>/duplicate/", views.testcase_duplicate_view, name="duplicate"),
    path("<int:pk>/archive/", views.testcase_archive_view, name="archive"),
]
