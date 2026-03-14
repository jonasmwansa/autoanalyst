"""
Celery tasks for automated data analysis pipeline.
Handles data ingestion, processing, analysis, and delivery.
"""

import logging
from celery import shared_task, group, chord
from django.utils import timezone
from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from datetime import timedelta
import os
import json

from automation_models import (
    Dataset, AnalysisPipeline, PipelineRun, Finding, AnalysisResult, GeneratedReport
)
from analysis_services import (
    DataValidationService, StatisticalAnalysisService, BehavioralAnalysisService,
    PatternAnalysisService, ReportGenerationService
)
import pandas as pd

logger = logging.getLogger(__name__)


@shared_task
def load_dataset_from_source(dataset_id: int):
    """Load data from various sources into memory."""
    try:
        dataset = Dataset.objects.get(id=dataset_id)
        
        # Handle different source types
        if dataset.source_type == Dataset.SourceType.CSV:
            df = pd.read_csv(dataset.config['file_path'])
        
        elif dataset.source_type == Dataset.SourceType.EXCEL:
            df = pd.read_excel(
                dataset.config['file_path'],
                sheet_name=dataset.config.get('sheet_name', 0)
            )
        
        elif dataset.source_type == Dataset.SourceType.DATABASE:
            from django.db import connections
            db_connection = connections[dataset.config['database']]
            df = pd.read_sql(dataset.config['query'], db_connection)
        
        elif dataset.source_type == Dataset.SourceType.GOOGLE_SHEETS:
            import gspread
            gc = gspread.oauth()
            sheet = gc.open_by_key(dataset.config['spreadsheet_id'])
            ws = sheet.worksheet(dataset.config.get('worksheet_name', 'Sheet1'))
            df = pd.DataFrame(ws.get_all_records())
        
        else:
            raise ValueError(f"Unsupported source type: {dataset.source_type}")
        
        # Update dataset metadata
        dataset.row_count = len(df)
        dataset.column_count = len(df.columns)
        dataset.schema = {col: str(df[col].dtype) for col in df.columns}
        dataset.last_synced = timezone.now()
        dataset.status = Dataset.Status.ACTIVE
        dataset.save()
        
        logger.info(f"Dataset {dataset.name} loaded: {len(df)} rows, {len(df.columns)} columns")
        
        return {
            'dataset_id': dataset_id,
            'rows': len(df),
            'columns': len(df.columns),
            'temp_path': f'/tmp/dataset_{dataset_id}.pkl'
        }
        
    except Exception as e:
        logger.error(f"Failed to load dataset {dataset_id}: {e}")
        dataset.status = Dataset.Status.ERROR
        dataset.save()
        raise


@shared_task
def validate_dataset(dataset_id: int):
    """Validate data quality."""
    try:
        dataset = Dataset.objects.get(id=dataset_id)
        
        # Load data (in production, use temp storage)
        # For now, we just validate the loaded data
        
        df = pd.read_pickle(f'/tmp/dataset_{dataset_id}.pkl')
        
        validation_result = DataValidationService.validate_dataset(df)
        column_types = DataValidationService.detect_column_types(df)
        
        dataset.schema = {
            **dataset.schema,
            'inferred_types': column_types,
            'quality_metrics': validation_result
        }
        dataset.save()
        
        logger.info(f"Dataset {dataset.name} validated. Quality score: {validation_result['overall_score']}")
        
        return {
            'dataset_id': dataset_id,
            'quality_score': validation_result['overall_score'],
            'issues_count': len(validation_result['issues'])
        }
        
    except Exception as e:
        logger.error(f"Failed to validate dataset {dataset_id}: {e}")
        raise


@shared_task
def analyze_statistics(pipeline_run_id: int):
    """Perform statistical analysis."""
    try:
        pipeline_run = PipelineRun.objects.get(id=pipeline_run_id)
        dataset = pipeline_run.pipeline.dataset
        
        # Load data
        df = pd.read_pickle(f'/tmp/dataset_{dataset.id}.pkl')
        
        stats_result = StatisticalAnalysisService.analyze_statistics(df)
        
        # Store results
        result = AnalysisResult.objects.get_or_create(pipeline_run=pipeline_run)[0]
        result.statistical_analysis = stats_result
        result.save()
        
        logger.info(f"Statistical analysis completed for pipeline run {pipeline_run_id}")
        
        return {
            'pipeline_run_id': pipeline_run_id,
            'analysis_type': 'statistical',
            'status': 'completed'
        }
        
    except Exception as e:
        logger.error(f"Statistical analysis failed for run {pipeline_run_id}: {e}")
        raise


@shared_task
def analyze_behavioral(pipeline_run_id: int):
    """Perform behavioral analysis."""
    try:
        pipeline_run = PipelineRun.objects.get(id=pipeline_run_id)
        dataset = pipeline_run.pipeline.dataset
        
        df = pd.read_pickle(f'/tmp/dataset_{dataset.id}.pkl')
        
        behavioral_results = {}
        
        # RFM Analysis
        schema = dataset.schema.get('inferred_types', {})
        date_cols = [col for col, dtype in schema.items() if 'datetime' in dtype.lower()]
        numeric_cols = [col for col, dtype in schema.items() if 'int' in dtype.lower() or 'float' in dtype.lower()]
        
        if date_cols and numeric_cols:
            behavioral_results['rfm'] = BehavioralAnalysisService.rfm_analysis(
                df, date_cols[0], numeric_cols[0]
            )
        
        # Segmentation
        behavioral_results['segmentation'] = BehavioralAnalysisService.segmentation(df)
        
        result = AnalysisResult.objects.get_or_create(pipeline_run=pipeline_run)[0]
        result.behavioral_analysis = behavioral_results
        result.save()
        
        logger.info(f"Behavioral analysis completed for pipeline run {pipeline_run_id}")
        
        return {
            'pipeline_run_id': pipeline_run_id,
            'analysis_type': 'behavioral',
            'status': 'completed'
        }
        
    except Exception as e:
        logger.error(f"Behavioral analysis failed for run {pipeline_run_id}: {e}")
        raise


@shared_task
def analyze_patterns(pipeline_run_id: int):
    """Perform pattern and trend analysis."""
    try:
        pipeline_run = PipelineRun.objects.get(id=pipeline_run_id)
        dataset = pipeline_run.pipeline.dataset
        
        df = pd.read_pickle(f'/tmp/dataset_{dataset.id}.pkl')
        
        pattern_results = {}
        
        schema = dataset.schema.get('inferred_types', {})
        date_cols = [col for col, dtype in schema.items() if 'datetime' in dtype.lower()]
        numeric_cols = [col for col, dtype in schema.items() if 'int' in dtype.lower() or 'float' in dtype.lower()]
        
        if date_cols and numeric_cols:
            date_col = date_cols[0]
            value_col = numeric_cols[0]
            
            # Trends
            pattern_results['trends'] = PatternAnalysisService.detect_trends(df, date_col, value_col)
            
            # Seasonality
            pattern_results['seasonality'] = PatternAnalysisService.detect_seasonality(df, date_col, value_col)
        
        result = AnalysisResult.objects.get_or_create(pipeline_run=pipeline_run)[0]
        result.pattern_analysis = pattern_results
        result.save()
        
        logger.info(f"Pattern analysis completed for pipeline run {pipeline_run_id}")
        
        return {
            'pipeline_run_id': pipeline_run_id,
            'analysis_type': 'patterns',
            'status': 'completed'
        }
        
    except Exception as e:
        logger.error(f"Pattern analysis failed for run {pipeline_run_id}: {e}")
        raise


@shared_task
def generate_findings(pipeline_run_id: int):
    """Generate findings from analysis results."""
    try:
        pipeline_run = PipelineRun.objects.get(id=pipeline_run_id)
        result = AnalysisResult.objects.get(pipeline_run=pipeline_run)
        
        findings_created = 0
        
        # Data quality findings
        if result.statistical_analysis.get('descriptive_stats'):
            for col, stats in result.statistical_analysis['descriptive_stats'].items():
                if stats['std'] > stats['mean']:
                    Finding.objects.create(
                        pipeline_run=pipeline_run,
                        finding_type='distribution',
                        title=f"High variability in {col}",
                        description=f"Column '{col}' has high standard deviation (σ={stats['std']:.2f}) relative to mean ({stats['mean']:.2f})",
                        severity='MEDIUM',
                        confidence=0.85,
                        details={'stats': stats}
                    )
                    findings_created += 1
        
        # Outlier findings
        if result.statistical_analysis.get('outliers'):
            for col, outlier_info in result.statistical_analysis['outliers'].items():
                if outlier_info['percentage'] > 5:
                    Finding.objects.create(
                        pipeline_run=pipeline_run,
                        finding_type='outlier',
                        title=f"Significant outliers detected in {col}",
                        description=f"{outlier_info['percentage']:.1f}% of {col} values are outliers",
                        severity='HIGH',
                        confidence=0.90,
                        details=outlier_info
                    )
                    findings_created += 1
        
        # Correlation findings
        if result.statistical_analysis.get('correlations', {}).get('strong_correlations'):
            for corr in result.statistical_analysis['correlations']['strong_correlations']:
                Finding.objects.create(
                    pipeline_run=pipeline_run,
                    finding_type='correlation',
                    title=f"Strong correlation between {corr['var1']} and {corr['var2']}",
                    description=f"Discovered strong positive correlation (r={corr['correlation']:.2f})",
                    severity='MEDIUM',
                    confidence=0.88,
                    details=corr,
                    recommendations=[
                        f"Investigate relationship between {corr['var1']} and {corr['var2']}",
                        f"Consider using one variable as a predictor for the other"
                    ]
                )
                findings_created += 1
        
        # Trend findings
        if result.pattern_analysis.get('trends'):
            trend = result.pattern_analysis['trends']
            Finding.objects.create(
                pipeline_run=pipeline_run,
                finding_type='trend',
                title=f"{trend['trend']} trend detected",
                description=f"Data shows {trend['trend'].lower()} trend. Recent change: {trend['change_pct']:.1f}%",
                severity='MEDIUM',
                confidence=trend.get('trend_strength', 0.85),
                details=trend,
                recommendations=[
                    f"Monitor {trend['trend'].lower()} trend closely",
                    "Investigate root causes of this trend"
                ]
            )
            findings_created += 1
        
        pipeline_run.total_findings = findings_created
        pipeline_run.save()
        
        logger.info(f"Generated {findings_created} findings for pipeline run {pipeline_run_id}")
        
        return {
            'pipeline_run_id': pipeline_run_id,
            'findings_created': findings_created
        }
        
    except Exception as e:
        logger.error(f"Finding generation failed for run {pipeline_run_id}: {e}")
        raise


@shared_task
def generate_report(pipeline_run_id: int):
    """Generate final report."""
    try:
        pipeline_run = PipelineRun.objects.get(id=pipeline_run_id)
        result = AnalysisResult.objects.get(pipeline_run=pipeline_run)
        
        # Generate summary
        summary = ReportGenerationService.generate_summary_report(pipeline_run, result)
        
        # Generate HTML
        html_content = ReportGenerationService.generate_html_report(summary)
        
        # Save report
        report = GeneratedReport.objects.create(
            pipeline_run=pipeline_run,
            title=summary['title'],
            format=GeneratedReport.format.choices[0][0],  # HTML
            html_content=html_content
        )
        
        logger.info(f"Report generated for pipeline run {pipeline_run_id}")
        
        return {
            'pipeline_run_id': pipeline_run_id,
            'report_id': report.id,
            'report_format': 'HTML'
        }
        
    except Exception as e:
        logger.error(f"Report generation failed for run {pipeline_run_id}: {e}")
        raise


@shared_task
def send_report_emails(pipeline_run_id: int):
    """Send generated report via email."""
    try:
        pipeline_run = PipelineRun.objects.get(id=pipeline_run_id)
        pipeline = pipeline_run.pipeline
        
        reports = pipeline_run.reports.all()
        
        if not reports.exists():
            logger.warning(f"No reports to send for pipeline run {pipeline_run_id}")
            return
        
        # Get recipients
        recipients = pipeline.delivery_recipients.get('email', [])
        
        if not recipients:
            logger.warning(f"No email recipients configured for pipeline {pipeline.name}")
            return
        
        # Send to each recipient
        for report in reports:
            email = EmailMessage(
                subject=f"[AutoAnalyst] {report.title}",
                body=render_to_string('emails/report_email.html', {
                    'pipeline_name': pipeline.name,
                    'dataset_name': pipeline.dataset.name,
                    'findings_count': pipeline_run.total_findings,
                    'report_url': f"{os.getenv('BASE_URL')}/reports/{report.id}"
                }),
                from_email=os.getenv('EMAIL_FROM', 'noreply@autoanalyst.com'),
                to=recipients
            )
            
            # Attach HTML report
            email.attach(f"{report.title}.html", report.html_content, "text/html")
            
            email.send(fail_silently=False)
        
        logger.info(f"Reports sent for pipeline run {pipeline_run_id}")
        
        return {
            'pipeline_run_id': pipeline_run_id,
            'recipients': recipients,
            'status': 'sent'
        }
        
    except Exception as e:
        logger.error(f"Email sending failed for run {pipeline_run_id}: {e}")
        raise


@shared_task
def run_analysis_pipeline(pipeline_id: int):
    """
    Main orchestration task that runs the entire analysis pipeline.
    Uses Celery group and chord for parallel execution.
    """
    try:
        pipeline = AnalysisPipeline.objects.get(id=pipeline_id)
        
        # Create pipeline run
        pipeline_run = PipelineRun.objects.create(
            pipeline=pipeline,
            status=PipelineRun.Status.RUNNING
        )
        
        logger.info(f"Starting pipeline run {pipeline_run.id} for pipeline {pipeline.name}")
        
        start_time = timezone.now()
        
        # Step 1: Load dataset
        load_result = load_dataset_from_source.apply_async(args=[pipeline.dataset.id]).get()
        
        # Step 2: Validate dataset
        validate_result = validate_dataset.apply_async(args=[pipeline.dataset.id]).get()
        
        # Step 3: Run analyses in parallel
        analysis_tasks = group(
            analyze_statistics.s(pipeline_run.id),
            analyze_behavioral.s(pipeline_run.id),
            analyze_patterns.s(pipeline_run.id),
        )
        
        analysis_results = analysis_tasks.apply_async().get()
        
        # Step 4: Generate findings
        findings_result = generate_findings.apply_async(args=[pipeline_run.id]).get()
        
        # Step 5: Generate report
        report_result = generate_report.apply_async(args=[pipeline_run.id]).get()
        
        # Step 6: Send notifications
        if 'email' in pipeline.delivery_methods:
            send_report_emails.apply_async(args=[pipeline_run.id])
        
        # Update pipeline run
        end_time = timezone.now()
        pipeline_run.status = PipelineRun.Status.COMPLETED
        pipeline_run.completed_at = end_time
        pipeline_run.duration_seconds = (end_time - start_time).total_seconds()
        pipeline_run.rows_processed = pipeline.dataset.row_count
        pipeline_run.save()
        
        # Update pipeline stats
        pipeline.last_run = end_time
        pipeline.total_runs += 1
        pipeline.successful_runs += 1
        pipeline.save()
        
        logger.info(f"Pipeline run {pipeline_run.id} completed successfully")
        
        return {
            'pipeline_run_id': pipeline_run.id,
            'status': 'completed',
            'findings': findings_result['findings_created'],
            'duration_seconds': pipeline_run.duration_seconds
        }
        
    except Exception as e:
        logger.error(f"Pipeline execution failed: {e}")
        
        # Mark run as failed
        try:
            pipeline_run.status = PipelineRun.Status.FAILED
            pipeline_run.error_message = str(e)
            pipeline_run.save()
        except:
            pass
        
        raise


@shared_task
def schedule_pipeline_runs():
    """
    Celery Beat task to schedule pipeline runs based on frequency.
    Runs every 5 minutes.
    """
    pipelines = AnalysisPipeline.objects.filter(
        status=AnalysisPipeline.Status.ACTIVE,
        schedule_enabled=True
    )
    
    for pipeline in pipelines:
        should_run = False
        
        if pipeline.schedule_frequency == 'hourly':
            should_run = pipeline.last_run is None or \
                        (timezone.now() - pipeline.last_run) >= timedelta(hours=1)
        
        elif pipeline.schedule_frequency == 'daily':
            should_run = pipeline.last_run is None or \
                        (timezone.now() - pipeline.last_run) >= timedelta(days=1)
        
        elif pipeline.schedule_frequency == 'weekly':
            should_run = pipeline.last_run is None or \
                        (timezone.now() - pipeline.last_run) >= timedelta(weeks=1)
        
        if should_run:
            run_analysis_pipeline.apply_async(args=[pipeline.id])
            pipeline.next_run = timezone.now() + timedelta(hours=1)
            pipeline.save()
