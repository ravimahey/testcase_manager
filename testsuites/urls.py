from django.urls import path
from . import views

app_name = "testsuites"

urlpatterns = [
    path("", views.testsuite_list_view, name="list"),
    path("create/", views.testsuite_create_view, name="create"),
    path("project/<str:project_key>/", views.testsuite_list_view, name="project_list"),
    path("project/<str:project_key>/create/", views.testsuite_create_view, name="project_create"),
    path("<int:pk>/", views.testsuite_detail_view, name="detail"),
    path("<int:pk>/edit/", views.testsuite_edit_view, name="edit"),
    path("<int:pk>/duplicate/", views.testsuite_duplicate_view, name="duplicate"),
    path("<int:pk>/archive/", views.testsuite_archive_view, name="archive"),
    path("<int:pk>/add-cases/", views.testsuite_add_cases_view, name="add_cases"),
    path("<int:pk>/remove-case/<int:case_pk>/", views.testsuite_remove_case_view, name="remove_case"),
    path("<int:pk>/reorder/<int:case_pk>/<str:direction>/", views.testsuite_reorder_case_view, name="reorder_case"),
]
