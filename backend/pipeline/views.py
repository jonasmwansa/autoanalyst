"""
pipeline/views.py
"""

from rest_framework import generics, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from core.mixins import TenantQuerySetMixin, CreatedByMixin, SoftDeleteMixin
from users.permissions import IsAnalystOrAbove, IsOwnerOrAdmin
from .models import Dataset, PipelineRun, StageResult, Finding, ExecutiveSummary, ScheduledPipeline
from .serializers import (
    DatasetSerializer, DatasetCreateSerializer,
    PipelineRunSerializer, PipelineRunCreateSerializer, PipelineRunListSerializer,
    StageResultSerializer, FindingSerializer,
    ExecutiveSummarySerializer, ScheduledPipelineSerializer,
)


class DatasetViewSet(TenantQuerySetMixin, CreatedByMixin, SoftDeleteMixin, ModelViewSet):
    """
    /api/v1/pipeline/datasets/             GET, POST
    /api/v1/pipeline/datasets/<id>/        GET, PATCH, DELETE
    /api/v1/pipeline/datasets/<id>/ingest/ POST — re-trigger ingestion
    """
    queryset = Dataset.objects.select_related("source", "created_by")
    permission_classes = [permissions.IsAuthenticated, IsAnalystOrAbove]
    lookup_field = "id"
    filterset_fields = ["status", "source"]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at", "row_count"]

    def get_serializer_class(self):
        if self.action == "create":
            return DatasetCreateSerializer
        return DatasetSerializer

    def perform_create(self, serializer):
        from django_tenants.utils import get_tenant
        dataset = serializer.save(created_by=self.request.user)
        # Kick off async ingestion
        from .tasks import ingest_dataset_task
        tenant = get_tenant(self.request)
        ingest_dataset_task.delay(str(dataset.id), tenant.schema_name)

    @action(detail=True, methods=["post"])
    def ingest(self, request, id=None):
        """Re-trigger ingestion for an existing dataset."""
        from .tasks import ingest_dataset_task
        from django_tenants.utils import get_tenant
        dataset = self.get_object()
        tenant = get_tenant(request)
        ingest_dataset_task.delay(str(dataset.id), tenant.schema_name)
        return Response({"status": "success", "message": "Ingestion queued."})


class PipelineRunViewSet(TenantQuerySetMixin, CreatedByMixin, SoftDeleteMixin, ModelViewSet):
    """
    /api/v1/pipeline/runs/             GET, POST
    /api/v1/pipeline/runs/<id>/        GET, DELETE
    /api/v1/pipeline/runs/<id>/cancel/ POST
    /api/v1/pipeline/runs/<id>/retry/  POST
    """
    permission_classes = [permissions.IsAuthenticated, IsAnalystOrAbove]
    lookup_field = "id"
    filterset_fields = ["status", "dataset"]
    ordering_fields = ["created_at", "started_at"]

    def get_queryset(self):
        qs = PipelineRun.objects.select_related(
            "dataset", "created_by", "executive_summary"
        ).prefetch_related("stage_results__findings")
        if self.action == "list":
            return qs
        return qs

    def get_serializer_class(self):
        if self.action == "create":
            return PipelineRunCreateSerializer
        if self.action == "list":
            return PipelineRunListSerializer
        return PipelineRunSerializer

    def perform_create(self, serializer):
        from django_tenants.utils import get_tenant
        from .tasks import run_pipeline_task
        run = serializer.save(created_by=self.request.user)
        tenant = get_tenant(self.request)
        result = run_pipeline_task.delay(str(run.id), tenant.schema_name)
        run.celery_task_id = result.id
        run.save(update_fields=["celery_task_id"])

    @action(detail=True, methods=["post"])
    def cancel(self, request, id=None):
        from celery.app.control import Control
        from celery import current_app
        run = self.get_object()
        if run.status not in (PipelineRun.Status.QUEUED, PipelineRun.Status.RUNNING):
            return Response({"detail": "Run is not in a cancellable state."}, status=400)
        if run.celery_task_id:
            current_app.control.revoke(run.celery_task_id, terminate=True)
        run.status = PipelineRun.Status.CANCELLED
        run.save(update_fields=["status"])
        return Response({"status": "success", "message": "Run cancelled."})

    @action(detail=True, methods=["post"])
    def retry(self, request, id=None):
        from django_tenants.utils import get_tenant
        from .tasks import run_pipeline_task
        run = self.get_object()
        if run.status not in (PipelineRun.Status.FAILED, PipelineRun.Status.CANCELLED):
            return Response({"detail": "Only failed or cancelled runs can be retried."}, status=400)
        # Reset stage results
        run.stage_results.all().delete()
        run.status = PipelineRun.Status.QUEUED
        run.error_message = ""
        run.started_at = None
        run.completed_at = None
        run.save()
        tenant = get_tenant(request)
        result = run_pipeline_task.delay(str(run.id), tenant.schema_name)
        run.celery_task_id = result.id
        run.save(update_fields=["celery_task_id"])
        return Response({"status": "success", "message": "Run queued for retry."})


class StageResultDetailView(generics.RetrieveAPIView):
    """GET /api/v1/pipeline/runs/<run_id>/stages/<stage>/"""
    serializer_class = StageResultSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return StageResult.objects.get(
            run_id=self.kwargs["run_id"],
            stage=self.kwargs["stage"],
        )


class FindingListView(TenantQuerySetMixin, generics.ListAPIView):
    """
    GET /api/v1/pipeline/findings/?run=<id>&severity=high&type=outlier
    """
    serializer_class = FindingSerializer
    permission_classes = [permissions.IsAuthenticated]
    queryset = Finding.objects.select_related("stage_result__run")
    filterset_fields = ["severity", "finding_type", "stage_result__run"]
    ordering_fields = ["severity", "confidence", "created_at"]


class ExecutiveSummaryDetailView(generics.RetrieveAPIView):
    """GET /api/v1/pipeline/runs/<run_id>/summary/"""
    serializer_class = ExecutiveSummarySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return ExecutiveSummary.objects.get(run_id=self.kwargs["run_id"])


class ScheduledPipelineViewSet(TenantQuerySetMixin, CreatedByMixin, ModelViewSet):
    """
    /api/v1/pipeline/schedules/
    """
    queryset = ScheduledPipeline.objects.select_related("dataset", "created_by")
    serializer_class = ScheduledPipelineSerializer
    permission_classes = [permissions.IsAuthenticated, IsAnalystOrAbove]
    lookup_field = "id"
