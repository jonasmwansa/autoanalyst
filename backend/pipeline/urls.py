"""pipeline/urls.py"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

app_name = "pipeline"

router = DefaultRouter()
router.register("datasets", views.DatasetViewSet, basename="dataset")
router.register("runs", views.PipelineRunViewSet, basename="run")
router.register("schedules", views.ScheduledPipelineViewSet, basename="schedule")

urlpatterns = [
    path("", include(router.urls)),

    # Stage result for a specific run
    path(
        "runs/<uuid:run_id>/stages/<str:stage>/",
        views.StageResultDetailView.as_view(),
        name="stage-result",
    ),

    # Executive summary for a run
    path(
        "runs/<uuid:run_id>/summary/",
        views.ExecutiveSummaryDetailView.as_view(),
        name="executive-summary",
    ),

    # Cross-run findings query
    path("findings/", views.FindingListView.as_view(), name="findings"),
]
