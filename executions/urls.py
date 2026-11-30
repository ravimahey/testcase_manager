from django.urls import path
from . import views

app_name = "executions"

urlpatterns = [
    path("", views.execution_list_view, name="list"),
    path("create/", views.execution_create_view, name="create"),
    path("project/<str:project_key>/", views.execution_list_view, name="project_list"),
    path("project/<str:project_key>/create/", views.execution_create_view, name="project_create"),
    path("<int:pk>/run/", views.execution_runner_view, name="runner"),
    path("<int:pk>/results/<int:result_pk>/update/", views.execution_update_result_view, name="update_result"),
    path("<int:pk>/results/<int:result_pk>/attach/", views.execution_upload_attachment_view, name="upload_attachment"),
    path("<int:pk>/complete/", views.execution_complete_view, name="complete"),
    path("<int:pk>/delete/", views.execution_delete_view, name="delete"),
]
