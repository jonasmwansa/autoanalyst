"""
pipeline/serializers.py
"""

from rest_framework import serializers
from .models import Dataset, PipelineRun, StageResult, Finding, ExecutiveSummary, ScheduledPipeline


class FindingSerializer(serializers.ModelSerializer):
    class Meta:
        model = Finding
        fields = [
            "id", "title", "detail", "finding_type", "severity",
            "chart_type", "chart_columns", "chart_config",
            "confidence", "created_at",
        ]


class StageResultSerializer(serializers.ModelSerializer):
    findings = FindingSerializer(many=True, read_only=True)
    duration_seconds = serializers.ReadOnlyField()

    class Meta:
        model = StageResult
        fields = [
            "id", "stage", "status", "raw_output", "structured_output",
            "ai_model", "tokens_used", "started_at", "completed_at",
            "duration_seconds", "error_message", "findings",
        ]
        read_only_fields = fields


class ExecutiveSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = ExecutiveSummary
        fields = [
            "id", "dataset_overview", "key_findings", "quality_assessment",
            "recommended_next_steps", "confidence_and_limitations",
            "full_markdown", "pdf_file", "pdf_generated_at",
            "created_at", "updated_at",
        ]
        read_only_fields = fields


class PipelineRunSerializer(serializers.ModelSerializer):
    stage_results = StageResultSerializer(many=True, read_only=True)
    executive_summary = ExecutiveSummarySerializer(read_only=True)
    duration_seconds = serializers.ReadOnlyField()
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = PipelineRun
        fields = [
            "id", "dataset", "name", "status", "celery_task_id",
            "stages_config", "run_all_stages", "selected_stages",
            "started_at", "completed_at", "duration_seconds",
            "error_message", "ai_model",
            "created_by_name", "created_at",
            "stage_results", "executive_summary",
        ]
        read_only_fields = [
            "id", "status", "celery_task_id", "started_at",
            "completed_at", "error_message", "created_at",
        ]

    def get_created_by_name(self, obj):
        return obj.created_by.full_name if obj.created_by else None


class PipelineRunCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = PipelineRun
        fields = ["dataset", "name", "stages_config", "run_all_stages", "selected_stages", "ai_model"]


class PipelineRunListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views — no nested stage results."""
    stage_count_completed = serializers.SerializerMethodField()
    duration_seconds = serializers.ReadOnlyField()

    class Meta:
        model = PipelineRun
        fields = [
            "id", "dataset", "name", "status",
            "started_at", "completed_at", "duration_seconds",
            "stage_count_completed", "created_at",
        ]

    def get_stage_count_completed(self, obj):
        return obj.stage_results.filter(status=StageResult.Status.COMPLETED).count()


class DatasetSerializer(serializers.ModelSerializer):
    run_count = serializers.SerializerMethodField()
    latest_run_status = serializers.SerializerMethodField()
    source_name = serializers.SerializerMethodField()

    class Meta:
        model = Dataset
        fields = [
            "id", "name", "description", "source", "source_name",
            "row_count", "column_count", "column_names", "column_types",
            "data_profile", "sample_rows", "status", "error_message",
            "run_count", "latest_run_status",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "row_count", "column_count", "column_names", "column_types",
            "data_profile", "sample_rows", "status", "error_message",
            "run_count", "latest_run_status", "created_at", "updated_at",
        ]

    def get_run_count(self, obj):
        return obj.runs.count()

    def get_latest_run_status(self, obj):
        latest = obj.runs.order_by("-created_at").first()
        return latest.status if latest else None

    def get_source_name(self, obj):
        return obj.source.name if obj.source else None


class DatasetCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Dataset
        fields = ["name", "description", "source"]


class ScheduledPipelineSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScheduledPipeline
        fields = [
            "id", "name", "dataset", "is_active", "frequency",
            "cron_expression", "last_run_at", "next_run_at", "created_at",
        ]
        read_only_fields = ["id", "last_run_at", "next_run_at", "created_at"]
