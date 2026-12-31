
from django.urls import path
from .views import (
    health_check,
    project_status_history,
    project_details,
)
urlpatterns = [
    path("v1/health/", health_check, name="health_check"),

    path(
        "v1/projects/<uuid:project_id>/history/",
        project_status_history,
        name="project-status-history",
    ),

    path(
     "v1/projects/<uuid:project_id>/",
     project_details,
     name="project-details",
    ),
]
