from django.urls import path
from . import views

app_name = "activity"

urlpatterns = [
    path("", views.activity_list_view, name="list"),
    path("project/<str:project_key>/", views.activity_list_view, name="project_list"),
]
