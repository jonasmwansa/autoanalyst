"""
Core models for data analysis automation system.
Handles datasets, analysis runs, findings, and results.
"""

from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone
from core.models import BaseModel
import json

User = get_user_model()


class Dataset(BaseModel):
    """
    Represents an uploaded or connected data source.
    Can be CSV, Excel, Database connection, Google Sheets, API, etc.
    """
    
    class SourceType(models.TextChoices):
        CSV = "csv", "CSV File"
        EXCEL = "excel", "Excel File"
        DATABASE = "database", "Database Connection"
        GOOGLE_SHEETS = "sheets", "Google Sheets"
        API = "api", "API Endpoint"
        CLOUD_STORAGE = "cloud", "Cloud Storage"
        WEBHOOK = "webhook", "Webhook"
    
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        ARCHIVED = "archived", "Archived"
        ERROR = "error", "Error"
    
    # Basic info
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    source_type = models.CharField(max_length=20, choices=SourceType.choices)
    
    # Owner
    tenant = models.ForeignKey('tenants.Tenant', on_delete=models.CASCADE, related_name='datasets')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    
    # Configuration
    config = models.JSONField(
        default=dict,
        help_text="Source-specific configuration (file path, API key, DB connection, etc.)"
    )
    
    # Schema
    schema = models.JSONField(
        default=dict,
        help_text="Column names, types, and metadata"
    )
    
    # Statistics
    row_count = models.BigIntegerField(default=0)
    column_count = models.IntegerField(default=0)
    file_size_mb = models.FloatField(default=0)
    
    # Status
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    last_synced = models.DateTimeField(null=True, blank=True)
    next_sync = models.DateTimeField(null=True, blank=True)
    
    # Auto-sync settings
    auto_sync_enabled = models.BooleanField(default=False)
    sync_frequency = models.CharField(
        max_length=20,
        choices=[
            ('hourly', 'Hourly'),
            ('daily', 'Daily'),
            ('weekly', 'Weekly'),
            ('monthly', 'Monthly'),
        ],
        default='daily'
    )
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} ({self.source_type})"


class AnalysisPipeline(BaseModel):
    """
    Defines an analysis workflow.
    Specifies what analyses to run and how to deliver results.
    """
    
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        ARCHIVED = "archived", "Archived"
    
    # Basic info
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    
    # Owner
    tenant = models.ForeignKey('tenants.Tenant', on_delete=models.CASCADE, related_name='pipelines')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    
    # Dataset
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name='pipelines')
    
    # Analysis config
    analysis_types = models.JSONField(
        default=list,
        help_text="List of analysis types to run: quality, statistical, behavioral, patterns"
    )
    
    ai_enabled = models.BooleanField(
        default=True,
        help_text="Generate AI insights and recommendations"
    )
    
    # Scheduling
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    schedule_enabled = models.BooleanField(default=False)
    schedule_frequency = models.CharField(
        max_length=20,
        choices=[
            ('manual', 'Manual'),
            ('hourly', 'Hourly'),
            ('daily', 'Daily'),
            ('weekly', 'Weekly'),
        ],
        default='manual'
    )
    
    # Delivery
    delivery_methods = models.JSONField(
        default=list,
        help_text="How to deliver results: email, slack, teams, s3"
    )
    
    delivery_recipients = models.JSONField(
        default=dict,
        help_text="Recipients by delivery method"
    )
    
    # Notifications
    notify_on_completion = models.BooleanField(default=True)
    notify_on_error = models.BooleanField(default=True)
    
    # Limits
    max_rows = models.IntegerField(default=1000000, help_text="Max rows to analyze")
    timeout_seconds = models.IntegerField(default=3600, help_text="Max execution time")
    
    # Status tracking
    last_run = models.DateTimeField(null=True, blank=True)
    next_run = models.DateTimeField(null=True, blank=True)
    total_runs = models.IntegerField(default=0)
    successful_runs = models.IntegerField(default=0)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} ({self.dataset.name})"


class PipelineRun(BaseModel):
    """
    A single execution of an analysis pipeline.
    Tracks status, results, and performance metrics.
    """
    
    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"
    
    # Basic info
    pipeline = models.ForeignKey(AnalysisPipeline, on_delete=models.CASCADE, related_name='runs')
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED)
    
    # Data snapshot
    rows_processed = models.BigIntegerField(default=0)
    data_hash = models.CharField(max_length=64, blank=True)  # Detect data changes
    
    # Timing
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Results
    total_findings = models.IntegerField(default=0)
    total_recommendations = models.IntegerField(default=0)
    
    # Performance
    duration_seconds = models.FloatField(default=0)
    tokens_used = models.BigIntegerField(default=0)
    estimated_cost = models.DecimalField(max_digits=10, decimal_places=4, default=0)
    
    # Error tracking
    error_message = models.TextField(blank=True)
    error_traceback = models.TextField(blank=True)
    
    # Output
    report_path = models.CharField(max_length=255, blank=True)
    dashboard_url = models.URLField(blank=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.pipeline.name} - {self.created_at.strftime('%Y-%m-%d %H:%M')}"


class Finding(BaseModel):
    """
    A single insight discovered during analysis.
    Contains findings, statistics, and recommendations.
    """
    
    class Status(models.TextChoices):
        GENERATED = "generated", "Generated"
        REVIEWED = "reviewed", "Reviewed"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        ARCHIVED = "archived", "Archived"
    
    class Severity(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"
    
    # Basic info
    pipeline_run = models.ForeignKey(PipelineRun, on_delete=models.CASCADE, related_name='findings')
    
    finding_type = models.CharField(
        max_length=50,
        choices=[
            ('data_quality', 'Data Quality'),
            ('outlier', 'Outlier'),
            ('correlation', 'Correlation'),
            ('trend', 'Trend'),
            ('distribution', 'Distribution'),
            ('pattern', 'Pattern'),
            ('anomaly', 'Anomaly'),
            ('recommendation', 'Recommendation'),
        ]
    )
    
    title = models.CharField(max_length=255)
    description = models.TextField()
    
    # Impact
    severity = models.CharField(max_length=20, choices=Severity.choices, default=Severity.MEDIUM)
    confidence = models.FloatField(default=0.0, help_text="0.0 to 1.0")
    estimated_impact = models.TextField(blank=True, help_text="Business impact description")
    
    # Details
    details = models.JSONField(default=dict, help_text="Technical details and data")
    metrics = models.JSONField(default=dict, help_text="Associated metrics")
    
    # Recommendation
    recommendations = models.JSONField(default=list, help_text="Suggested actions")
    
    # Status
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.GENERATED)
    
    # Visualization
    chart_type = models.CharField(
        max_length=50,
        blank=True,
        choices=[
            ('line', 'Line Chart'),
            ('bar', 'Bar Chart'),
            ('pie', 'Pie Chart'),
            ('scatter', 'Scatter Plot'),
            ('heatmap', 'Heatmap'),
            ('table', 'Table'),
        ]
    )
    chart_data = models.JSONField(default=dict, blank=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['pipeline_run', 'finding_type']),
            models.Index(fields=['severity', 'status']),
        ]
    
    def __str__(self):
        return f"{self.finding_type}: {self.title[:50]}"


class AnalysisResult(BaseModel):
    """
    Aggregated results from a pipeline run.
    Summary statistics and key metrics.
    """
    
    # Reference
    pipeline_run = models.OneToOneField(PipelineRun, on_delete=models.CASCADE, related_name='result')
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name='results')
    
    # Summary stats
    summary = models.JSONField(
        default=dict,
        help_text={
            'total_records': 0,
            'analysis_time_seconds': 0,
            'data_quality_score': 0,
            'findings_count': 0,
        }
    )
    
    # By analysis type
    quality_analysis = models.JSONField(default=dict)
    statistical_analysis = models.JSONField(default=dict)
    behavioral_analysis = models.JSONField(default=dict)
    pattern_analysis = models.JSONField(default=dict)
    
    # Key insights
    top_findings = models.JSONField(default=list, help_text="Top 10 findings by severity/importance")
    key_recommendations = models.JSONField(default=list, help_text="Top recommendations")
    
    # Comparisons
    comparison_with_previous = models.JSONField(
        default=dict,
        help_text="How current results compare to previous run"
    )
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Results for {self.pipeline_run.pipeline.name}"


class ReportTemplate(BaseModel):
    """
    Template for generating reports from analysis results.
    """
    
    class ReportFormat(models.TextChoices):
        HTML = "html", "HTML"
        PDF = "pdf", "PDF"
        POWERPOINT = "ppt", "PowerPoint"
        EXCEL = "excel", "Excel"
        MARKDOWN = "md", "Markdown"
    
    name = models.CharField(max_length=255)
    format = models.CharField(max_length=20, choices=ReportFormat.choices, default=ReportFormat.HTML)
    tenant = models.ForeignKey('tenants.Tenant', on_delete=models.CASCADE, related_name='report_templates')
    
    # Content
    title_template = models.CharField(max_length=255)
    sections = models.JSONField(
        default=list,
        help_text="List of sections: executive_summary, data_quality, findings, recommendations, trends"
    )
    
    # Styling
    template_html = models.TextField(blank=True, help_text="HTML template with placeholders")
    css_styling = models.TextField(blank=True)
    
    # Settings
    include_charts = models.BooleanField(default=True)
    include_tables = models.BooleanField(default=True)
    include_metadata = models.BooleanField(default=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} ({self.format})"


class GeneratedReport(BaseModel):
    """
    Generated report from a pipeline run.
    """
    
    pipeline_run = models.ForeignKey(PipelineRun, on_delete=models.CASCADE, related_name='reports')
    template = models.ForeignKey(ReportTemplate, on_delete=models.SET_NULL, null=True)
    
    title = models.CharField(max_length=255)
    format = models.CharField(max_length=20, choices=ReportTemplate.ReportFormat.choices)
    
    # File storage
    file_path = models.CharField(max_length=255, help_text="S3 path to generated report")
    file_size_mb = models.FloatField(default=0)
    
    # Content
    html_content = models.TextField(blank=True)
    
    # Sharing
    is_shareable = models.BooleanField(default=True)
    share_token = models.CharField(max_length=64, blank=True, unique=True)
    shared_with = models.JSONField(default=list, help_text="List of recipients")
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.title} - {self.format.upper()}"
