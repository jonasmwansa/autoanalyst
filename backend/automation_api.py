"""
REST API serializers and views for automation system.
"""

from rest_framework import serializers, viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.shortcuts import get_object_or_404

from automation_models import (
    Dataset, AnalysisPipeline, PipelineRun, Finding, AnalysisResult, GeneratedReport
)
from pipeline_tasks import run_analysis_pipeline
import logging

logger = logging.getLogger(__name__)


# ============= SERIALIZERS =============

class DatasetSerializer(serializers.ModelSerializer):
    """Serializer for Dataset model."""
    
    quality_score = serializers.SerializerMethodField()
    last_synced_ago = serializers.SerializerMethodField()
    
    class Meta:
        model = Dataset
        fields = [
            'id', 'name', 'description', 'source_type', 'status',
            'row_count', 'column_count', 'file_size_mb',
            'last_synced', 'last_synced_ago', 'quality_score',
            'auto_sync_enabled', 'sync_frequency', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']
    
    def get_quality_score(self, obj):
        quality_metrics = obj.schema.get('quality_metrics', {})
        return quality_metrics.get('overall_score', 0)
    
    def get_last_synced_ago(self, obj):
        from django.utils.timesince import timesince
        if obj.last_synced:
            return f"{timesince(obj.last_synced)} ago"
        return "Never"


class FindingSerializer(serializers.ModelSerializer):
    """Serializer for Finding model."""
    
    severity_display = serializers.CharField(source='get_severity_display', read_only=True)
    finding_type_display = serializers.CharField(source='get_finding_type_display', read_only=True)
    
    class Meta:
        model = Finding
        fields = [
            'id', 'finding_type', 'finding_type_display',
            'title', 'description', 'severity', 'severity_display',
            'confidence', 'estimated_impact', 'recommendations',
            'chart_type', 'status', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class AnalysisResultSerializer(serializers.ModelSerializer):
    """Serializer for AnalysisResult model."""
    
    top_findings = FindingSerializer(many=True, read_only=True)
    
    class Meta:
        model = AnalysisResult
        fields = [
            'id', 'summary', 'quality_analysis',
            'statistical_analysis', 'behavioral_analysis',
            'pattern_analysis', 'top_findings', 'key_recommendations'
        ]
        read_only_fields = fields


class PipelineRunSerializer(serializers.ModelSerializer):
    """Serializer for PipelineRun model."""
    
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    findings = FindingSerializer(many=True, read_only=True)
    result = AnalysisResultSerializer(read_only=True)
    duration_formatted = serializers.SerializerMethodField()
    
    class Meta:
        model = PipelineRun
        fields = [
            'id', 'pipeline', 'status', 'status_display',
            'rows_processed', 'started_at', 'completed_at', 'duration_formatted',
            'total_findings', 'total_recommendations', 'tokens_used',
            'estimated_cost', 'error_message', 'findings', 'result', 'created_at'
        ]
        read_only_fields = fields
    
    def get_duration_formatted(self, obj):
        minutes = int(obj.duration_seconds / 60)
        seconds = int(obj.duration_seconds % 60)
        return f"{minutes}m {seconds}s" if minutes > 0 else f"{seconds}s"


class AnalysisPipelineSerializer(serializers.ModelSerializer):
    """Serializer for AnalysisPipeline model."""
    
    dataset_name = serializers.CharField(source='dataset.name', read_only=True)
    latest_run = PipelineRunSerializer(source='runs.first', read_only=True)
    success_rate = serializers.SerializerMethodField()
    
    class Meta:
        model = AnalysisPipeline
        fields = [
            'id', 'name', 'description', 'dataset', 'dataset_name',
            'status', 'schedule_enabled', 'schedule_frequency',
            'analysis_types', 'ai_enabled', 'delivery_methods',
            'notify_on_completion', 'notify_on_error',
            'last_run', 'next_run', 'total_runs', 'success_rate',
            'latest_run', 'created_at'
        ]
        read_only_fields = ['id', 'created_at', 'latest_run']
    
    def get_success_rate(self, obj):
        if obj.total_runs == 0:
            return 0
        return round((obj.successful_runs / obj.total_runs) * 100, 2)


class GeneratedReportSerializer(serializers.ModelSerializer):
    """Serializer for GeneratedReport model."""
    
    format_display = serializers.CharField(source='get_format_display', read_only=True)
    
    class Meta:
        model = GeneratedReport
        fields = [
            'id', 'pipeline_run', 'title', 'format', 'format_display',
            'file_path', 'file_size_mb', 'is_shareable', 'share_token',
            'created_at'
        ]
        read_only_fields = ['id', 'created_at', 'share_token']


# ============= VIEWSETS =============

class DatasetViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing datasets.
    Supports creating, updating, and deleting data sources.
    """
    
    serializer_class = DatasetSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return Dataset.objects.filter(tenant=self.request.user.tenant)
    
    def perform_create(self, serializer):
        serializer.save(
            tenant=self.request.user.tenant,
            created_by=self.request.user
        )
    
    @action(detail=True, methods=['post'])
    def sync_now(self, request, pk=None):
        """Manually trigger data sync for a dataset."""
        dataset = self.get_object()
        
        from pipeline_tasks import load_dataset_from_source
        load_dataset_from_source.apply_async(args=[dataset.id])
        
        return Response({'status': 'sync started'})
    
    @action(detail=True, methods=['post'])
    def validate(self, request, pk=None):
        """Validate a dataset's data quality."""
        dataset = self.get_object()
        
        from pipeline_tasks import validate_dataset
        validate_dataset.apply_async(args=[dataset.id])
        
        return Response({'status': 'validation started'})
    
    @action(detail=True, methods=['get'])
    def preview(self, request, pk=None):
        """Get a preview of the dataset."""
        dataset = self.get_object()
        
        # Load first 100 rows
        try:
            import pandas as pd
            if dataset.source_type == Dataset.SourceType.CSV:
                df = pd.read_csv(dataset.config['file_path'], nrows=100)
                preview = df.to_dict(orient='records')
            else:
                preview = []
            
            return Response({
                'preview': preview,
                'total_rows': dataset.row_count,
                'columns': list(df.columns) if 'df' in locals() else []
            })
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class AnalysisPipelineViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing analysis pipelines.
    Define what analyses to run and how to deliver results.
    """
    
    serializer_class = AnalysisPipelineSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return AnalysisPipeline.objects.filter(
            tenant=self.request.user.tenant
        ).prefetch_related('runs')
    
    def perform_create(self, serializer):
        serializer.save(
            tenant=self.request.user.tenant,
            created_by=self.request.user
        )
    
    @action(detail=True, methods=['post'])
    def run_now(self, request, pk=None):
        """Trigger an immediate pipeline run."""
        pipeline = self.get_object()
        
        task = run_analysis_pipeline.apply_async(args=[pipeline.id])
        
        return Response({
            'status': 'Pipeline started',
            'task_id': task.id,
            'pipeline_id': pipeline.id
        })
    
    @action(detail=True, methods=['get'])
    def runs_history(self, request, pk=None):
        """Get execution history for a pipeline."""
        pipeline = self.get_object()
        runs = pipeline.runs.all().order_by('-created_at')[:50]
        
        serializer = PipelineRunSerializer(runs, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['get'])
    def statistics(self, request, pk=None):
        """Get pipeline statistics."""
        pipeline = self.get_object()
        
        runs = pipeline.runs.filter(status=PipelineRun.Status.COMPLETED)
        
        if not runs.exists():
            return Response({
                'total_runs': 0,
                'avg_duration': 0,
                'avg_findings': 0,
                'avg_cost': 0
            })
        
        import django.db.models as models
        stats = runs.aggregate(
            count=models.Count('id'),
            avg_duration=models.Avg('duration_seconds'),
            avg_findings=models.Avg('total_findings'),
            avg_cost=models.Avg('estimated_cost'),
            total_cost=models.Sum('estimated_cost')
        )
        
        return Response({
            'total_runs': stats['count'],
            'successful_runs': pipeline.successful_runs,
            'avg_duration_seconds': round(stats['avg_duration'] or 0, 2),
            'avg_findings': round(stats['avg_findings'] or 0, 2),
            'avg_cost_usd': round(float(stats['avg_cost'] or 0), 4),
            'total_cost_usd': round(float(stats['total_cost'] or 0), 2)
        })


class PipelineRunViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing pipeline run results.
    Read-only access to execution history and findings.
    """
    
    serializer_class = PipelineRunSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return PipelineRun.objects.filter(
            pipeline__tenant=self.request.user.tenant
        ).select_related('pipeline').prefetch_related('findings')
    
    @action(detail=True, methods=['get'])
    def export(self, request, pk=None):
        """Export pipeline run results as JSON."""
        run = self.get_object()
        
        serializer = PipelineRunSerializer(run)
        
        return Response(serializer.data)


class FindingViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing findings.
    Supports filtering, sorting, and bulk operations.
    """
    
    serializer_class = FindingSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return Finding.objects.filter(
            pipeline_run__pipeline__tenant=self.request.user.tenant
        ).select_related('pipeline_run')
    
    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context
    
    @action(detail=False, methods=['get'])
    def by_severity(self, request):
        """Get findings grouped by severity."""
        findings = self.get_queryset()
        
        grouped = {}
        for severity in [Finding.Severity.CRITICAL, Finding.Severity.HIGH, 
                        Finding.Severity.MEDIUM, Finding.Severity.LOW]:
            count = findings.filter(severity=severity).count()
            grouped[severity] = count
        
        return Response(grouped)
    
    @action(detail=False, methods=['get'])
    def by_type(self, request):
        """Get findings grouped by type."""
        findings = self.get_queryset()
        
        grouped = {}
        for ftype, flabel in Finding._meta.get_field('finding_type').choices:
            count = findings.filter(finding_type=ftype).count()
            grouped[flabel] = count
        
        return Response(grouped)
    
    @action(detail=True, methods=['post'])
    def mark_reviewed(self, request, pk=None):
        """Mark a finding as reviewed."""
        finding = self.get_object()
        finding.status = Finding.Status.REVIEWED
        finding.save()
        
        return Response({'status': 'marked as reviewed'})


class GeneratedReportViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for accessing generated reports.
    """
    
    serializer_class = GeneratedReportSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return GeneratedReport.objects.filter(
            pipeline_run__pipeline__tenant=self.request.user.tenant
        )
    
    @action(detail=True, methods=['get'])
    def download(self, request, pk=None):
        """Download a report file."""
        report = self.get_object()
        
        # Serve file from storage
        # Implementation depends on your storage backend (S3, local, etc.)
        return Response({'download_url': report.file_path})
    
    @action(detail=True, methods=['get'])
    def html(self, request, pk=None):
        """Get HTML content of a report."""
        report = self.get_object()
        
        return Response({
            'title': report.title,
            'html': report.html_content
        })
