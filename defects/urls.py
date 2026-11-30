from django.urls import path
from . import views

app_name = "defects"

urlpatterns = [
    path("", views.defect_list_view, name="list"),
    path("create/", views.defect_create_view, name="create"),
    path("project/<str:project_key>/", views.defect_list_view, name="project_list"),
    path("project/<str:project_key>/create/", views.defect_create_view, name="project_create"),
    path("<int:pk>/", views.defect_detail_view, name="detail"),
    path("<int:pk>/edit/", views.defect_edit_view, name="edit"),
    path("<int:pk>/attach/", views.defect_upload_attachment_view, name="upload_attachment"),
    path("<int:pk>/status/", views.defect_status_update_view, name="status_update"),
]
