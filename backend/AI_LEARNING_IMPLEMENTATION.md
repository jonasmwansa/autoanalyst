# AutoAnalyst: AI Learning System Implementation Guide

## Overview

This guide provides **production-ready code** for implementing the feedback loop and performance tracking system that enables AutoAnalyst to learn from findings and improve accuracy over time.

---

## PART 1: Feedback Loop System (4 hours)

### 1.1 Database Models

**File**: `backend/core/feedback_models.py`

```python
"""
core/feedback_models.py
Feedback and validation system for AI findings.
Enables learning from user corrections and accuracy assessment.
"""

from django.db import models
from django.contrib.auth import get_user_model
from core.models import BaseModel
from pipeline.models import Finding

User = get_user_model()


class FindingFeedback(BaseModel):
    """
    User validation & feedback on a Finding.
    Enables scoring the accuracy of AI-generated insights.
    """
    
    class Accuracy(models.TextChoices):
        ACCURATE = "accurate", "Accurate"
        PARTIALLY_ACCURATE = "partial", "Partially Accurate"
        INACCURATE = "inaccurate", "Inaccurate"
        UNCLEAR = "unclear", "Unclear"
    
    class Usefulness(models.TextChoices):
        VERY_USEFUL = "very_useful", "Very Useful"
        SOMEWHAT_USEFUL = "somewhat_useful", "Somewhat Useful"
        NOT_USEFUL = "not_useful", "Not Useful"
    
    finding = models.OneToOneField(
        Finding,
        on_delete=models.CASCADE,
        related_name="user_feedback"
    )
    
    # Validation
    accuracy = models.CharField(
        max_length=20,
        choices=Accuracy.choices,
        null=True,
        blank=True,
        help_text="Is the finding accurate?"
    )
    
    usefulness = models.CharField(
        max_length=20,
        choices=Usefulness.choices,
        null=True,
        blank=True,
        help_text="Is the finding useful for decision-making?"
    )
    
    # Rating
    rating = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="1-5 quality rating"
    )
    
    # Feedback text
    notes = models.TextField(
        blank=True,
        help_text="User's detailed feedback"
    )
    
    # Correction
    correction_required = models.BooleanField(
        default=False,
        help_text="Did the user provide a correction?"
    )
    
    correction_detail = models.TextField(
        blank=True,
        help_text="What should the finding have been?"
    )
    
    # Who validated
    validated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="finding_feedback"
    )
    
    validated_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ["-validated_at"]
        verbose_name = "Finding Feedback"
    
    def __str__(self):
        return f"Feedback on {self.finding.title[:50]}"
    
    @property
    def is_positive(self):
        """Was this finding viewed positively?"""
        return self.accuracy in [self.Accuracy.ACCURATE, self.Accuracy.PARTIALLY_ACCURATE]
    
    @property
    def is_useful_rating(self):
        """Was this finding rated as useful?"""
        return self.usefulness in [self.Usefulness.VERY_USEFUL, self.Usefulness.SOMEWHAT_USEFUL]


class RejectedFinding(BaseModel):
    """
    Track findings that users flagged as incorrect or irrelevant.
    Used to identify patterns in AI errors.
    """
    
    class RejectionReason(models.TextChoices):
        INCORRECT_DATA = "incorrect_data", "Finding based on incorrect data interpretation"
        MISSING_CONTEXT = "missing_context", "AI missed important context"
        FALSE_POSITIVE = "false_positive", "Finding is a false positive"
        ALREADY_KNOWN = "already_known", "We already know this"
        IRRELEVANT = "irrelevant", "Not relevant to our analysis"
        OVERCONFIDENT = "overconfident", "AI overstated confidence"
        OTHER = "other", "Other"
    
    finding_feedback = models.ForeignKey(
        FindingFeedback,
        on_delete=models.CASCADE,
        related_name="rejection"
    )
    
    reason = models.CharField(
        max_length=50,
        choices=RejectionReason.choices,
        help_text="Why was this finding rejected?"
    )
    
    explanation = models.TextField(
        blank=True,
        help_text="Detailed explanation of the rejection"
    )
    
    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Rejected Finding"
    
    def __str__(self):
        return f"Rejection: {self.reason}"


class ApprovedFinding(BaseModel):
    """
    Track findings that users validated as correct and useful.
    Used to identify patterns in successful AI insights.
    """
    
    finding_feedback = models.OneToOneField(
        FindingFeedback,
        on_delete=models.CASCADE,
        related_name="approval"
    )
    
    # Action taken based on this finding
    action_taken = models.TextField(
        blank=True,
        help_text="What action was taken based on this finding?"
    )
    
    # Outcome
    outcome = models.TextField(
        blank=True,
        help_text="What was the result of acting on this finding?"
    )
    
    # Impact metric
    impact_score = models.FloatField(
        default=0.0,
        help_text="0-10 scale: business impact of acting on this finding"
    )
    
    approval_timestamp = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ["-approval_timestamp"]
        verbose_name = "Approved Finding"
    
    def __str__(self):
        return f"Approval: {self.finding_feedback.finding.title[:50]}"


class FindingIssueReport(BaseModel):
    """
    Allow users to report specific issues with findings.
    Structured to help identify systematic LLM weaknesses.
    """
    
    class IssueCategory(models.TextChoices):
        HALLUCINATION = "hallucination", "Finding details not in data (hallucination)"
        INCOMPLETE = "incomplete", "Finding is accurate but incomplete"
        CONFLICTING = "conflicting", "Contradicts another finding"
        INTERPRETATION = "interpretation", "Misinterprets the data"
        SEVERITY = "severity", "Severity level is wrong"
        CONFIDENCE = "confidence", "Confidence score is wrong"
        OTHER = "other", "Other issue"
    
    finding = models.ForeignKey(
        Finding,
        on_delete=models.CASCADE,
        related_name="issue_reports"
    )
    
    issue_category = models.CharField(
        max_length=50,
        choices=IssueCategory.choices
    )
    
    description = models.TextField(
        help_text="Detailed description of the issue"
    )
    
    # Suggested correction
    suggested_correction = models.TextField(
        blank=True,
        help_text="How should this finding be corrected?"
    )
    
    # Who reported
    reported_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    
    reported_at = models.DateTimeField(auto_now_add=True)
    
    # Resolution
    is_resolved = models.BooleanField(default=False)
    resolution_notes = models.TextField(blank=True)
    
    class Meta:
        ordering = ["-reported_at"]
        verbose_name = "Finding Issue Report"
    
    def __str__(self):
        return f"{self.issue_category}: {self.finding.title[:50]}"
```

### 1.2 Serializers

**File**: `backend/core/feedback_serializers.py`

```python
"""
core/feedback_serializers.py
Serializers for feedback and learning system.
"""

from rest_framework import serializers
from core.feedback_models import (
    FindingFeedback, RejectedFinding, ApprovedFinding, FindingIssueReport
)


class FindingFeedbackSerializer(serializers.ModelSerializer):
    """Serializer for feedback on findings."""
    
    accuracy_display = serializers.CharField(
        source='get_accuracy_display',
        read_only=True
    )
    usefulness_display = serializers.CharField(
        source='get_usefulness_display',
        read_only=True
    )
    validated_by_name = serializers.CharField(
        source='validated_by.get_full_name',
        read_only=True
    )
    is_positive = serializers.BooleanField(read_only=True)
    is_useful_rating = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = FindingFeedback
        fields = [
            'id',
            'finding',
            'accuracy',
            'accuracy_display',
            'usefulness',
            'usefulness_display',
            'rating',
            'notes',
            'correction_required',
            'correction_detail',
            'validated_by',
            'validated_by_name',
            'validated_at',
            'is_positive',
            'is_useful_rating'
        ]
        read_only_fields = ['id', 'validated_by', 'validated_at']


class RejectedFindingSerializer(serializers.ModelSerializer):
    """Serializer for rejected findings."""
    
    reason_display = serializers.CharField(source='get_reason_display', read_only=True)
    
    class Meta:
        model = RejectedFinding
        fields = [
            'id',
            'finding_feedback',
            'reason',
            'reason_display',
            'explanation',
            'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class ApprovedFindingSerializer(serializers.ModelSerializer):
    """Serializer for approved findings."""
    
    class Meta:
        model = ApprovedFinding
        fields = [
            'id',
            'finding_feedback',
            'action_taken',
            'outcome',
            'impact_score',
            'approval_timestamp'
        ]
        read_only_fields = ['id', 'approval_timestamp']


class FindingIssueReportSerializer(serializers.ModelSerializer):
    """Serializer for finding issues."""
    
    issue_category_display = serializers.CharField(
        source='get_issue_category_display',
        read_only=True
    )
    reported_by_name = serializers.CharField(
        source='reported_by.get_full_name',
        read_only=True
    )
    
    class Meta:
        model = FindingIssueReport
        fields = [
            'id',
            'finding',
            'issue_category',
            'issue_category_display',
            'description',
            'suggested_correction',
            'reported_by',
            'reported_by_name',
            'reported_at',
            'is_resolved',
            'resolution_notes'
        ]
        read_only_fields = ['id', 'reported_by', 'reported_at']
```

### 1.3 API Views

**File**: `backend/core/feedback_views.py`

```python
"""
core/feedback_views.py
API endpoints for feedback and learning system.
"""

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from pipeline.models import Finding
from core.feedback_models import (
    FindingFeedback, RejectedFinding, ApprovedFinding, FindingIssueReport
)
from core.feedback_serializers import (
    FindingFeedbackSerializer, RejectedFindingSerializer,
    ApprovedFindingSerializer, FindingIssueReportSerializer
)


class FindingFeedbackViewSet(viewsets.ViewSet):
    """
    Endpoints for providing feedback on findings.
    
    POST /api/findings/{id}/feedback/
        - accuracy: accurate | partial | inaccurate | unclear
        - usefulness: very_useful | somewhat_useful | not_useful
        - rating: 1-5
        - notes: free text feedback
        - correction_required: bool
        - correction_detail: the correction
    
    GET /api/findings/{id}/feedback/
        - Get existing feedback for a finding
    """
    
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['post'])
    def submit_feedback(self, request):
        """Submit feedback on a finding."""
        finding_id = request.data.get('finding_id')
        
        if not finding_id:
            return Response(
                {'error': 'finding_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            finding = Finding.objects.get(id=finding_id)
        except Finding.DoesNotExist:
            return Response(
                {'error': 'Finding not found'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Create or update feedback
        feedback, created = FindingFeedback.objects.update_or_create(
            finding=finding,
            defaults={
                'accuracy': request.data.get('accuracy'),
                'usefulness': request.data.get('usefulness'),
                'rating': request.data.get('rating'),
                'notes': request.data.get('notes', ''),
                'correction_required': request.data.get('correction_required', False),
                'correction_detail': request.data.get('correction_detail', ''),
                'validated_by': request.user
            }
        )
        
        # If rejected, create rejection record
        if request.data.get('is_rejected'):
            RejectedFinding.objects.get_or_create(
                finding_feedback=feedback,
                defaults={
                    'reason': request.data.get('rejection_reason', 'other'),
                    'explanation': request.data.get('rejection_detail', '')
                }
            )
        
        # If approved, create approval record
        if request.data.get('is_approved'):
            ApprovedFinding.objects.update_or_create(
                finding_feedback=feedback,
                defaults={
                    'action_taken': request.data.get('action_taken', ''),
                    'outcome': request.data.get('outcome', ''),
                    'impact_score': request.data.get('impact_score', 0.0)
                }
            )
        
        serializer = FindingFeedbackSerializer(feedback)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    @action(detail=False, methods=['get'])
    def get_feedback(self, request):
        """Get feedback for a finding."""
        finding_id = request.query_params.get('finding_id')
        
        if not finding_id:
            return Response(
                {'error': 'finding_id is required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            feedback = FindingFeedback.objects.get(finding_id=finding_id)
            serializer = FindingFeedbackSerializer(feedback)
            return Response(serializer.data)
        except FindingFeedback.DoesNotExist:
            return Response(
                {'message': 'No feedback yet'},
                status=status.HTTP_404_NOT_FOUND
            )
    
    @action(detail=False, methods=['get'])
    def feedback_stats(self, request):
        """Get feedback statistics."""
        total_feedback = FindingFeedback.objects.count()
        accurate = FindingFeedback.objects.filter(
            accuracy=FindingFeedback.Accuracy.ACCURATE
        ).count()
        useful = FindingFeedback.objects.filter(
            usefulness__in=[
                FindingFeedback.Usefulness.VERY_USEFUL,
                FindingFeedback.Usefulness.SOMEWHAT_USEFUL
            ]
        ).count()
        
        accuracy_rate = (accurate / total_feedback * 100) if total_feedback > 0 else 0
        usefulness_rate = (useful / total_feedback * 100) if total_feedback > 0 else 0
        
        return Response({
            'total_feedback': total_feedback,
            'accurate_count': accurate,
            'useful_count': useful,
            'accuracy_rate': round(accuracy_rate, 2),
            'usefulness_rate': round(usefulness_rate, 2),
            'avg_rating': FindingFeedback.objects.filter(
                rating__isnull=False
            ).values('finding__stage_result__stage').annotate(
                avg=models.Avg('rating')
            )
        })


class FindingIssueReportViewSet(viewsets.ModelViewSet):
    """
    API for reporting issues with findings.
    Helps identify systematic weaknesses in AI analysis.
    """
    
    serializer_class = FindingIssueReportSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return FindingIssueReport.objects.select_related(
            'finding', 'reported_by'
        ).order_by('-reported_at')
    
    def create(self, request, *args, **kwargs):
        """Report an issue with a finding."""
        request.data._mutable = True
        request.data['reported_by'] = request.user.id
        
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    
    @action(detail=False, methods=['get'])
    def by_category(self, request):
        """Get issue reports grouped by category."""
        category = request.query_params.get('category')
        
        if category:
            reports = FindingIssueReport.objects.filter(
                issue_category=category
            )
        else:
            reports = FindingIssueReport.objects.all()
        
        # Group by category
        grouped = {}
        for category_choice, category_label in FindingIssueReport.IssueCategory.choices:
            count = reports.filter(issue_category=category_choice).count()
            grouped[category_label] = count
        
        return Response(grouped)
    
    @action(detail=True, methods=['post'])
    def mark_resolved(self, request, pk=None):
        """Mark an issue as resolved."""
        report = self.get_object()
        report.is_resolved = True
        report.resolution_notes = request.data.get('resolution_notes', '')
        report.save()
        
        return Response({
            'message': 'Issue marked as resolved',
            'report': FindingIssueReportSerializer(report).data
        })
```

### 1.4 URL Routes

**File**: `backend/core/feedback_urls.py`

```python
"""
core/feedback_urls.py
URL configuration for feedback system.
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from core.feedback_views import FindingFeedbackViewSet, FindingIssueReportViewSet

router = DefaultRouter()
router.register(r'issue-reports', FindingIssueReportViewSet, basename='issue-report')

urlpatterns = [
    path('feedback/', FindingFeedbackViewSet.as_view({'post': 'submit_feedback', 'get': 'get_feedback'})),
    path('feedback/stats/', FindingFeedbackViewSet.as_view({'get': 'feedback_stats'})),
    path('', include(router.urls)),
]
```

### 1.5 Integration with Main URLs

**Update**: `backend/autoanalyst/urls.py`

```python
# Add this to urlpatterns:
path('api/feedback/', include('core.feedback_urls')),
```

---

## PART 2: Performance Metrics System (5 hours)

### 2.1 Models

**File**: `backend/core/metrics_models.py`

```python
"""
core/metrics_models.py
Track AI model performance and improvement over time.
"""

from django.db import models
from django.db.models import Avg, Count
from core.models import BaseModel


class FindingTypeMetrics(BaseModel):
    """
    Aggregate performance metrics for each finding type.
    Updated automatically based on user feedback.
    """
    
    finding_type = models.CharField(
        max_length=50,
        choices=[
            ('data_quality', 'Data Quality'),
            ('outlier', 'Outlier'),
            ('correlation', 'Correlation'),
            ('trend', 'Trend'),
            ('distribution', 'Distribution'),
            ('recommendation', 'Recommendation'),
            ('visualization', 'Visualization'),
        ],
        unique=True
    )
    
    # Count metrics
    total_generated = models.PositiveIntegerField(default=0)
    total_validated = models.PositiveIntegerField(default=0)
    total_accurate = models.PositiveIntegerField(default=0)
    total_useful = models.PositiveIntegerField(default=0)
    
    # Performance rates
    accuracy_rate = models.FloatField(
        default=0.0,
        help_text="Percentage of findings rated as accurate"
    )
    usefulness_rate = models.FloatField(
        default=0.0,
        help_text="Percentage of findings rated as useful"
    )
    avg_rating = models.FloatField(
        default=0.0,
        help_text="Average quality rating (1-5 scale)"
    )
    
    # Trend
    validation_trend = models.CharField(  # improving | stable | declining
        max_length=20,
        default='stable'
    )
    
    # Common issues
    common_issues = models.JSONField(
        default=dict,
        help_text="Top reported issues for this finding type"
    )
    
    last_updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Finding Type Metrics"
    
    def __str__(self):
        return f"{self.finding_type}: {self.accuracy_rate:.1f}% accuracy"
    
    @staticmethod
    def update_all():
        """Recalculate all metrics from feedback."""
        from pipeline.models import Finding
        from core.feedback_models import FindingFeedback
        
        for finding_type, _ in FindingTypeMetrics._meta.get_field('finding_type').choices:
            findings = Finding.objects.filter(finding_type=finding_type)
            feedbacks = FindingFeedback.objects.filter(finding__in=findings)
            
            metrics, _ = FindingTypeMetrics.objects.get_or_create(
                finding_type=finding_type
            )
            
            metrics.total_generated = findings.count()
            metrics.total_validated = feedbacks.count()
            metrics.total_accurate = feedbacks.filter(
                accuracy=FindingFeedback.Accuracy.ACCURATE
            ).count()
            metrics.total_useful = feedbacks.filter(
                usefulness__in=[
                    FindingFeedback.Usefulness.VERY_USEFUL,
                    FindingFeedback.Usefulness.SOMEWHAT_USEFUL
                ]
            ).count()
            
            if metrics.total_validated > 0:
                metrics.accuracy_rate = (metrics.total_accurate / metrics.total_validated) * 100
                metrics.usefulness_rate = (metrics.total_useful / metrics.total_validated) * 100
                ratings = feedbacks.filter(rating__isnull=False).values_list(
                    'rating', flat=True
                )
                if ratings:
                    metrics.avg_rating = sum(ratings) / len(ratings)
            
            metrics.save()


class StageMetrics(BaseModel):
    """
    Performance metrics per pipeline stage.
    """
    
    stage = models.CharField(
        max_length=50,
        choices=[
            ('cleaning', 'Cleaning'),
            ('transformation', 'Transformation'),
            ('analysis', 'Analysis'),
            ('visualization', 'Visualization'),
            ('summary', 'Summary'),
        ],
        unique=True
    )
    
    # Counts
    total_runs = models.PositiveIntegerField(default=0)
    successful_runs = models.PositiveIntegerField(default=0)
    failed_runs = models.PositiveIntegerField(default=0)
    
    # Performance
    success_rate = models.FloatField(default=0.0)
    avg_duration_seconds = models.FloatField(default=0.0)
    avg_tokens_used = models.PositiveIntegerField(default=0)
    
    # Quality
    avg_findings_per_run = models.FloatField(default=0.0)
    avg_finding_quality = models.FloatField(default=0.0)
    
    last_updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Stage Metrics"
    
    def __str__(self):
        return f"{self.stage}: {self.success_rate:.1f}% success"


class AIModelMetrics(BaseModel):
    """
    Track performance of different AI models.
    Enables comparing GPT-4o vs future models.
    """
    
    model_name = models.CharField(
        max_length=100,
        unique=True,
        help_text="e.g., gpt-4o, gpt-4-turbo, claude-3"
    )
    
    # Counts
    total_runs = models.PositiveIntegerField(default=0)
    total_findings = models.PositiveIntegerField(default=0)
    total_feedback = models.PositiveIntegerField(default=0)
    
    # Performance
    overall_accuracy = models.FloatField(default=0.0)
    overall_usefulness = models.FloatField(default=0.0)
    avg_rating = models.FloatField(default=0.0)
    
    # Cost
    total_tokens_used = models.BigIntegerField(default=0)
    estimated_cost = models.DecimalField(
        max_digits=10, decimal_places=2, default=0.0,
        help_text="Estimated cost USD"
    )
    
    # Reliability
    error_rate = models.FloatField(default=0.0)
    hallucination_rate = models.FloatField(default=0.0)
    
    last_updated = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "AI Model Metrics"
    
    def __str__(self):
        return f"{self.model_name}: {self.overall_accuracy:.1f}% accuracy"


class MetricsSnapshot(BaseModel):
    """
    Daily snapshot of system performance metrics.
    Enables tracking trends over time.
    """
    
    # Daily counts
    pipelines_run = models.PositiveIntegerField(default=0)
    datasets_ingested = models.PositiveIntegerField(default=0)
    total_findings = models.PositiveIntegerField(default=0)
    feedback_received = models.PositiveIntegerField(default=0)
    
    # Performance
    avg_accuracy = models.FloatField(default=0.0)
    avg_usefulness = models.FloatField(default=0.0)
    successful_runs_pct = models.FloatField(default=0.0)
    
    # Cost
    total_tokens = models.BigIntegerField(default=0)
    estimated_daily_cost = models.DecimalField(
        max_digits=10, decimal_places=2, default=0.0
    )
    
    snapshot_date = models.DateField(auto_now_add=True)
    
    class Meta:
        ordering = ["-snapshot_date"]
        verbose_name = "Metrics Snapshot"
    
    def __str__(self):
        return f"Snapshot {self.snapshot_date}: {self.avg_accuracy:.1f}% accuracy"
```

### 2.2 Services

**File**: `backend/core/metrics_services.py`

```python
"""
core/metrics_services.py
Services for updating and aggregating metrics.
"""

from django.db.models import Avg, Count, Q
from django.utils import timezone
from datetime import timedelta

from pipeline.models import Finding, StageResult, PipelineRun
from core.feedback_models import FindingFeedback, FindingIssueReport
from core.metrics_models import (
    FindingTypeMetrics, StageMetrics, AIModelMetrics, MetricsSnapshot
)


class MetricsService:
    """Centralized service for metrics management."""
    
    @staticmethod
    def update_finding_type_metrics(finding_type: str):
        """Recalculate metrics for a specific finding type."""
        findings = Finding.objects.filter(finding_type=finding_type)
        feedbacks = FindingFeedback.objects.filter(finding__in=findings)
        
        metrics, _ = FindingTypeMetrics.objects.get_or_create(
            finding_type=finding_type
        )
        
        metrics.total_generated = findings.count()
        metrics.total_validated = feedbacks.count()
        metrics.total_accurate = feedbacks.filter(
            accuracy=FindingFeedback.Accuracy.ACCURATE
        ).count()
        metrics.total_useful = feedbacks.filter(
            usefulness__in=[
                FindingFeedback.Usefulness.VERY_USEFUL,
                FindingFeedback.Usefulness.SOMEWHAT_USEFUL
            ]
        ).count()
        
        if metrics.total_validated > 0:
            metrics.accuracy_rate = (metrics.total_accurate / metrics.total_validated) * 100
            metrics.usefulness_rate = (metrics.total_useful / metrics.total_validated) * 100
            
            ratings = feedbacks.filter(rating__isnull=False)
            if ratings.exists():
                metrics.avg_rating = ratings.aggregate(Avg('rating'))['rating__avg'] or 0
        
        # Calculate common issues
        issues = FindingIssueReport.objects.filter(
            finding__in=findings,
            is_resolved=False
        ).values('issue_category').annotate(
            count=Count('id')
        ).order_by('-count')[:5]
        
        metrics.common_issues = {
            str(issue['issue_category']): issue['count']
            for issue in issues
        }
        
        metrics.save()
        return metrics
    
    @staticmethod
    def update_all_finding_metrics():
        """Update metrics for all finding types."""
        for finding_type, _ in FindingTypeMetrics._meta.get_field('finding_type').choices:
            MetricsService.update_finding_type_metrics(finding_type)
    
    @staticmethod
    def update_stage_metrics(stage: str):
        """Recalculate metrics for a specific pipeline stage."""
        stage_results = StageResult.objects.filter(stage=stage)
        
        metrics, _ = StageMetrics.objects.get_or_create(stage=stage)
        
        metrics.total_runs = stage_results.count()
        metrics.successful_runs = stage_results.filter(
            status=StageResult.Status.COMPLETED
        ).count()
        metrics.failed_runs = stage_results.filter(
            status=StageResult.Status.FAILED
        ).count()
        
        if metrics.total_runs > 0:
            metrics.success_rate = (metrics.successful_runs / metrics.total_runs) * 100
        
        # Duration averages
        completed = stage_results.filter(
            started_at__isnull=False,
            completed_at__isnull=False
        )
        if completed.exists():
            durations = []
            for result in completed:
                duration = (result.completed_at - result.started_at).total_seconds()
                durations.append(duration)
            metrics.avg_duration_seconds = sum(durations) / len(durations)
        
        # Token usage
        metrics.avg_tokens_used = stage_results.filter(
            tokens_used__gt=0
        ).aggregate(Avg('tokens_used'))['tokens_used__avg'] or 0
        
        # Findings quality
        findings = Finding.objects.filter(stage_result__in=stage_results)
        if findings.exists():
            metrics.avg_findings_per_run = findings.count() / metrics.total_runs
            
            feedbacks = FindingFeedback.objects.filter(finding__in=findings)
            if feedbacks.exists():
                metrics.avg_finding_quality = feedbacks.aggregate(
                    Avg('rating')
                )['rating__avg'] or 0
        
        metrics.save()
        return metrics
    
    @staticmethod
    def update_all_stage_metrics():
        """Update metrics for all stages."""
        for stage, _ in StageMetrics._meta.get_field('stage').choices:
            MetricsService.update_stage_metrics(stage)
    
    @staticmethod
    def update_model_metrics(model_name: str):
        """Recalculate metrics for a specific AI model."""
        runs = PipelineRun.objects.filter(ai_model=model_name)
        stage_results = StageResult.objects.filter(ai_model=model_name)
        findings = Finding.objects.filter(
            stage_result__ai_model=model_name
        )
        feedbacks = FindingFeedback.objects.filter(finding__in=findings)
        
        metrics, _ = AIModelMetrics.objects.get_or_create(model_name=model_name)
        
        metrics.total_runs = runs.count()
        metrics.total_findings = findings.count()
        metrics.total_feedback = feedbacks.count()
        
        # Performance
        if feedbacks.exists():
            metric.overall_accuracy = (
                feedbacks.filter(
                    accuracy=FindingFeedback.Accuracy.ACCURATE
                ).count() / feedbacks.count() * 100
            )
            metrics.overall_usefulness = (
                feedbacks.filter(
                    usefulness__in=[
                        FindingFeedback.Usefulness.VERY_USEFUL,
                        FindingFeedback.Usefulness.SOMEWHAT_USEFUL
                    ]
                ).count() / feedbacks.count() * 100
            )
            metrics.avg_rating = feedbacks.filter(
                rating__isnull=False
            ).aggregate(Avg('rating'))['rating__avg'] or 0
        
        # Tokens & Cost
        metrics.total_tokens_used = stage_results.aggregate(
            Sum('tokens_used')
        )['tokens_used__sum'] or 0
        
        # Cost calculation (adjust per your pricing)
        # GPT-4o: $0.03/1K input, $0.06/1K output tokens
        metrics.estimated_cost = (metrics.total_tokens_used / 1000) * 0.05  # Approximation
        
        # Reliability
        failed_runs = runs.filter(status=PipelineRun.Status.FAILED).count()
        if metrics.total_runs > 0:
            metrics.error_rate = (failed_runs / metrics.total_runs) * 100
        
        # Hallucination rate (from issue reports)
        hallucinations = FindingIssueReport.objects.filter(
            finding__in=findings,
            issue_category=FindingIssueReport.IssueCategory.HALLUCINATION
        ).count()
        if metrics.total_findings > 0:
            metrics.hallucination_rate = (hallucinations / metrics.total_findings) * 100
        
        metrics.save()
        return metrics
    
    @staticmethod
    def create_daily_snapshot():
        """Create a daily snapshot of system metrics."""
        yesterday = timezone.now() - timedelta(days=1)
        
        pipelines_run = PipelineRun.objects.filter(
            created_at__date=yesterday.date(),
            status=PipelineRun.Status.COMPLETED
        ).count()
        
        datasets_ingested = PipelineRun.objects.filter(
            created_at__date=yesterday.date()
        ).values('dataset').distinct().count()
        
        total_findings = Finding.objects.filter(
            created_at__date=yesterday.date()
        ).count()
        
        feedback_received = FindingFeedback.objects.filter(
            validated_at__date=yesterday.date()
        ).count()
        
        # Performance
        feedbacks = FindingFeedback.objects.all()
        if feedbacks.exists():
            avg_accuracy = (
                feedbacks.filter(
                    accuracy=FindingFeedback.Accuracy.ACCURATE
                ).count() / feedbacks.count() * 100
            )
            avg_usefulness = (
                feedbacks.filter(
                    usefulness__in=[
                        FindingFeedback.Usefulness.VERY_USEFUL,
                        FindingFeedback.Usefulness.SOMEWHAT_USEFUL
                    ]
                ).count() / feedbacks.count() * 100
            )
        else:
            avg_accuracy = 0
            avg_usefulness = 0
        
        runs = PipelineRun.objects.filter(created_at__date=yesterday.date())
        successful = runs.filter(status=PipelineRun.Status.COMPLETED).count()
        successful_runs_pct = (successful / runs.count() * 100) if runs.exists() else 0
        
        # Cost
        stage_results = StageResult.objects.filter(
            created_at__date=yesterday.date()
        )
        total_tokens = stage_results.aggregate(Sum('tokens_used'))['tokens_used__sum'] or 0
        estimated_daily_cost = (total_tokens / 1000) * 0.05
        
        snapshot = MetricsSnapshot.objects.create(
            pipelines_run=pipelines_run,
            datasets_ingested=datasets_ingested,
            total_findings=total_findings,
            feedback_received=feedback_received,
            avg_accuracy=avg_accuracy,
            avg_usefulness=avg_usefulness,
            successful_runs_pct=successful_runs_pct,
            total_tokens=total_tokens,
            estimated_daily_cost=estimated_daily_cost
        )
        
        return snapshot
```

### 2.3 Celery Tasks for Maintenance

**Update**: `backend/core/tasks.py`

```python
from celery import shared_task
from core.metrics_services import MetricsService
import logging

logger = logging.getLogger(__name__)

@shared_task
def update_metrics_hourly():
    """Update all metrics every hour."""
    try:
        MetricsService.update_all_finding_metrics()
        MetricsService.update_all_stage_metrics()
        logger.info("Hourly metrics update completed")
    except Exception as e:
        logger.error(f"Metrics update failed: {e}")

@shared_task
def create_daily_snapshot():
    """Create daily metrics snapshot."""
    try:
        snapshot = MetricsService.create_daily_snapshot()
        logger.info(f"Daily snapshot created: accuracy {snapshot.avg_accuracy:.1f}%")
    except Exception as e:
        logger.error(f"Daily snapshot creation failed: {e}")
```

---

## PART 3: Setup & Integration (2 hours)

### 3.1 Update Settings

**File**: `backend/autoanalyst/settings.py`

Add to `INSTALLED_APPS`:
```python
INSTALLED_APPS = [
    # ... existing ...
    'core.feedback',  # Feedback system
    'core.metrics',   # Metrics system
]
```

Add Celery Beat schedule:
```python
from celery.schedules import crontab

CELERY_BEAT_SCHEDULE = {
    # ... existing tasks ...
    'update-metrics-hourly': {
        'task': 'core.tasks.update_metrics_hourly',
        'schedule': crontab(minute=0),  # Every hour
    },
    'create-daily-snapshot': {
        'task': 'core.tasks.create_daily_snapshot',
        'schedule': crontab(hour=1, minute=0),  # 1 AM daily
    },
}
```

### 3.2 Migrations

```bash
cd backend
python manage.py makemigrations core
python manage.py migrate_schemas --shared
python manage.py migrate_schemas
```

### 3.3 Register in Admin

**File**: `backend/core/admin.py`

```python
from django.contrib import admin
from core.feedback_models import (
    FindingFeedback, RejectedFinding, ApprovedFinding, FindingIssueReport
)
from core.metrics_models import (
    FindingTypeMetrics, StageMetrics, AIModelMetrics, MetricsSnapshot
)

@admin.register(FindingFeedback)
class FindingFeedbackAdmin(admin.ModelAdmin):
    list_display = ('finding', 'accuracy', 'usefulness', 'rating', 'validated_by', 'validated_at')
    list_filter = ('accuracy', 'usefulness', 'validated_at')
    search_fields = ('finding__title', 'notes')

@admin.register(RejectedFinding)
class RejectedFindingAdmin(admin.ModelAdmin):
    list_display = ('finding_feedback', 'reason', 'created_at')
    list_filter = ('reason', 'created_at')

@admin.register(ApprovedFinding)
class ApprovedFindingAdmin(admin.ModelAdmin):
    list_display = ('finding_feedback', 'impact_score', 'approval_timestamp')
    list_filter = ('impact_score', 'approval_timestamp')

@admin.register(FindingIssueReport)
class FindingIssueReportAdmin(admin.ModelAdmin):
    list_display = ('finding', 'issue_category', 'reported_by', 'is_resolved', 'reported_at')
    list_filter = ('issue_category', 'is_resolved', 'reported_at')
    actions = ['mark_resolved']

@admin.register(FindingTypeMetrics)
class FindingTypeMetricsAdmin(admin.ModelAdmin):
    list_display = ('finding_type', 'accuracy_rate', 'usefulness_rate', 'avg_rating')
    list_filter = ('finding_type', 'last_updated')

@admin.register(StageMetrics)
class StageMetricsAdmin(admin.ModelAdmin):
    list_display = ('stage', 'success_rate', 'avg_duration_seconds', 'avg_rating')

@admin.register(AIModelMetrics)
class AIModelMetricsAdmin(admin.ModelAdmin):
    list_display = ('model_name', 'overall_accuracy', 'error_rate', 'estimated_cost')

@admin.register(MetricsSnapshot)
class MetricsSnapshotAdmin(admin.ModelAdmin):
    list_display = ('snapshot_date', 'pipelines_run', 'avg_accuracy', 'estimated_daily_cost')
    list_filter = ('snapshot_date',)
```

### 3.4 Update Main URLs

**File**: `backend/autoanalyst/urls.py`

```python
path('api/feedback/', include('core.feedback_urls')),
```

---

## IMPLEMENTATION CHECKLIST

- [ ] Copy `core/feedback_models.py` 
- [ ] Copy `core/feedback_serializers.py`
- [ ] Copy `core/feedback_views.py`
- [ ] Copy `core/feedback_urls.py`
- [ ] Copy `core/metrics_models.py`
- [ ] Copy `core/metrics_services.py`
- [ ] Copy `core/tasks.py` (new tasks)
- [ ] Update `settings.py` (INSTALLED_APPS, CELERY_BEAT_SCHEDULE)
- [ ] Update `core/admin.py` (register models)
- [ ] Update `autoanalyst/urls.py` (add feedback URLs)
- [ ] Run migrations
- [ ] Test API endpoints
- [ ] Test Celery tasks

---

## TEST THE SYSTEM

```bash
# Test feedback submission
curl -X POST http://localhost:8000/api/feedback/ \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "finding_id": 1,
    "accuracy": "accurate",
    "usefulness": "very_useful",
    "rating": 5,
    "is_approved": true,
    "action_taken": "Fixed NULL values"
  }'

# View metrics
curl http://localhost:8000/api/feedback/stats/ \
  -H "Authorization: Bearer {token}"

# View performance by stage
curl http://localhost:8000/admin/core/stagemetrics/ \
  -H "Authorization: Bearer {token}"
```

---

**Total Implementation Time**: ~11 hours  
**Enables**: Learning, improvement tracking, accuracy scoring

This system transforms AutoAnalyst from a one-time analysis tool into a **learning system** that improves over time!
