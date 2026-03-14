"""
pipeline/models.py
The heart of AutoAnalyst.

Hierarchy:
  Dataset              — a snapshot of data from a connector
    └── PipelineRun    — one full execution of all 5 analysis stages
          └── StageResult  — result of a single stage (cleaning, transform, etc.)
  Finding              — an individual insight extracted from a stage
  ExecutiveSummary     — the final boardroom-ready summary of a run
  ScheduledPipeline    — cron config to re-run a pipeline automatically
"""

from django.db import models
from django.contrib.postgres.fields import ArrayField
from core.models import BaseModel


class Dataset(BaseModel):
    """
    A versioned snapshot of data, loaded from a DataSource.
    Stores profile metadata (schema, row count, column stats) as JSON
    so the analysis engine doesn't need to re-fetch the raw data.
    """
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    source = models.ForeignKey(
        "connectors.DataSource",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="datasets",
    )

    # Snapshot metadata — populated by the ingestion task
    row_count = models.PositiveIntegerField(default=0)
    column_count = models.PositiveIntegerField(default=0)
    column_names = ArrayField(models.CharField(max_length=255), default=list, blank=True)
    column_types = models.JSONField(default=dict, blank=True)  # {col: dtype}

    # Rich profile for the AI engine (nulls, uniques, min/max/mean/std per col)
    data_profile = models.JSONField(
        default=dict, blank=True,
        help_text="Statistical profile computed by pandas-profiling / custom profiler."
    )

    # Cached sample rows (first 50) for display and AI prompting
    sample_rows = models.JSONField(default=list, blank=True)

    # The raw data snapshot as Parquet stored on disk/S3 (path only here)
    snapshot_file = models.FileField(
        upload_to="datasets/snapshots/", null=True, blank=True,
        help_text="Parquet snapshot for fast re-analysis."
    )

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        LOADING = "loading", "Loading"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Dataset"

    def __str__(self):
        return f"{self.name} ({self.row_count} rows)"


class PipelineRun(BaseModel):
    """
    One complete execution of the 5-stage analysis pipeline on a Dataset.
    Orchestrated by a Celery task.
    """

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="runs")
    name = models.CharField(max_length=255, blank=True)  # Optional user-given label
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.QUEUED, db_index=True)
    celery_task_id = models.CharField(max_length=255, blank=True)

    # Run config — which stages to execute, any custom instructions
    stages_config = models.JSONField(
        default=dict, blank=True,
        help_text="Per-stage custom prompts or toggles."
    )
    run_all_stages = models.BooleanField(default=True)
    selected_stages = ArrayField(
        models.CharField(max_length=50), default=list, blank=True,
        help_text="If run_all_stages=False, which stages to run."
    )

    # Timing
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)

    # AI model used for this run (inherits from tenant settings, can be overridden)
    ai_model = models.CharField(max_length=100, default="local-deterministic")

    @property
    def duration_seconds(self):
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Pipeline Run"

    def __str__(self):
        return f"Run #{str(self.id)[:8]} — {self.status}"


class StageResult(models.Model):
    """
    The AI-generated output for one stage within a PipelineRun.
    """

    class Stage(models.TextChoices):
        CLEANING = "cleaning", "Data Cleaning"
        TRANSFORMATION = "transformation", "Transformation"
        ANALYSIS = "analysis", "Statistical Analysis"
        VISUALIZATION = "visualization", "Visualization Recommendations"
        SUMMARY = "summary", "Executive Summary"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"
        SKIPPED = "skipped", "Skipped"

    id = models.AutoField(primary_key=True)  # Simple int PK is fine here
    run = models.ForeignKey(PipelineRun, on_delete=models.CASCADE, related_name="stage_results")

    stage = models.CharField(max_length=30, choices=Stage.choices, db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)

    # Raw AI output (markdown prose)
    raw_output = models.TextField(blank=True)

    # Structured output — parsed from raw_output for UI rendering
    structured_output = models.JSONField(
        default=dict, blank=True,
        help_text="Parsed insights: [{title, detail, severity/type}]"
    )

    # The actual prompt sent to the AI (useful for debugging/auditing)
    prompt_used = models.TextField(blank=True)
    ai_model = models.CharField(max_length=100, blank=True)
    tokens_used = models.PositiveIntegerField(default=0)

    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        unique_together = [("run", "stage")]
        ordering = ["stage"]
        verbose_name = "Stage Result"

    def __str__(self):
        return f"{self.run} / {self.stage}"

    @property
    def duration_seconds(self):
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None


class Finding(models.Model):
    """
    An individual structured insight extracted from a StageResult.
    Powers the findings card list and severity dashboard.
    """

    class Severity(models.TextChoices):
        INFO = "info", "Info"
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    class FindingType(models.TextChoices):
        DATA_QUALITY = "data_quality", "Data Quality"
        OUTLIER = "outlier", "Outlier"
        CORRELATION = "correlation", "Correlation"
        TREND = "trend", "Trend"
        DISTRIBUTION = "distribution", "Distribution"
        RECOMMENDATION = "recommendation", "Recommendation"
        VISUALIZATION = "visualization", "Visualization"

    id = models.AutoField(primary_key=True)
    stage_result = models.ForeignKey(StageResult, on_delete=models.CASCADE, related_name="findings")

    title = models.CharField(max_length=500)
    detail = models.TextField()
    finding_type = models.CharField(max_length=30, choices=FindingType.choices, db_index=True)
    severity = models.CharField(max_length=20, choices=Severity.choices, default=Severity.INFO)

    # For visualization findings: chart spec
    chart_type = models.CharField(max_length=50, blank=True)
    chart_columns = ArrayField(models.CharField(max_length=255), default=list, blank=True)
    chart_config = models.JSONField(default=dict, blank=True)

    # Confidence score (0.0–1.0) from the AI reasoning
    confidence = models.FloatField(default=1.0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-severity", "-confidence"]
        verbose_name = "Finding"

    def __str__(self):
        return f"[{self.severity}] {self.title[:60]}"


class ExecutiveSummary(models.Model):
    """
    The final executive summary generated after all stages complete.
    Displayed on the run results page and exportable as PDF.
    """
    run = models.OneToOneField(PipelineRun, on_delete=models.CASCADE, related_name="executive_summary")

    # Structured sections
    dataset_overview = models.TextField(blank=True)
    key_findings = models.JSONField(default=list, blank=True)    # [{point, implication}]
    quality_assessment = models.TextField(blank=True)
    recommended_next_steps = models.JSONField(default=list, blank=True)  # [str]
    confidence_and_limitations = models.TextField(blank=True)

    # Full markdown version for rendering / export
    full_markdown = models.TextField(blank=True)

    # Export tracking
    pdf_file = models.FileField(upload_to="summaries/pdf/", null=True, blank=True)
    pdf_generated_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Executive Summary"

    def __str__(self):
        return f"Summary for {self.run}"


class ScheduledPipeline(BaseModel):
    """
    Cron-based automatic re-run of a pipeline on a dataset.
    Powered by Celery Beat.
    """

    class Frequency(models.TextChoices):
        HOURLY = "hourly", "Every Hour"
        DAILY = "daily", "Daily"
        WEEKLY = "weekly", "Weekly"
        MONTHLY = "monthly", "Monthly"
        CUSTOM = "custom", "Custom (cron expression)"

    name = models.CharField(max_length=255)
    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="schedules")
    is_active = models.BooleanField(default=True)

    frequency = models.CharField(max_length=20, choices=Frequency.choices, default=Frequency.DAILY)
    cron_expression = models.CharField(
        max_length=100, blank=True,
        help_text="Used when frequency=custom. e.g. '0 9 * * 1' (Mon 9am)"
    )

    # The celery-beat PeriodicTask id for management
    celery_task_id = models.CharField(max_length=255, blank=True)

    last_run_at = models.DateTimeField(null=True, blank=True)
    next_run_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "Scheduled Pipeline"

    def __str__(self):
        return f"{self.name} ({self.frequency})"
