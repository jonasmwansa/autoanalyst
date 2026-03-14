"""
pipeline/tasks.py
Celery tasks for async pipeline execution and dataset ingestion.
All tasks are tenant-aware via django-tenants context.
"""

import logging
from celery import shared_task
from django_tenants.utils import schema_context

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def run_pipeline_task(self, run_id: str, schema_name: str):
    """
    Celery task to execute a full pipeline run.
    Runs inside the correct tenant schema.
    """
    with schema_context(schema_name):
        try:
            from .engine import run_full_pipeline
            run_full_pipeline(run_id)
        except Exception as exc:
            logger.error(f"Pipeline task failed for run {run_id}: {exc}")
            raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2)
def ingest_dataset_task(self, dataset_id: str, schema_name: str):
    """
    Loads raw data from the DataSource, computes the statistical profile,
    caches sample rows, and saves a Parquet snapshot.
    """
    with schema_context(schema_name):
        try:
            from .models import Dataset
            from connectors.services import DataSourceService
            import pandas as pd
            import numpy as np
            import json

            dataset = Dataset.objects.get(id=dataset_id)
            dataset.status = Dataset.Status.LOADING
            dataset.save(update_fields=["status"])

            df = DataSourceService.fetch_data(dataset.source)

            # Basic metadata
            dataset.row_count = len(df)
            dataset.column_count = len(df.columns)
            dataset.column_names = list(df.columns)
            dataset.column_types = {col: str(df[col].dtype) for col in df.columns}

            # Statistical profile
            profile = {}
            for col in df.columns:
                series = df[col]
                non_null = series.dropna()
                numeric = pd.to_numeric(non_null, errors="coerce").dropna()
                is_numeric = len(numeric) / max(len(non_null), 1) > 0.8
                profile[col] = {
                    "total": len(series),
                    "missing": int(series.isna().sum()),
                    "missing_pct": round(series.isna().mean() * 100, 2),
                    "unique": int(series.nunique()),
                    "is_numeric": is_numeric,
                    "sample": [str(v) for v in non_null.head(5).tolist()],
                }
                if is_numeric and len(numeric) > 0:
                    profile[col].update({
                        "min": float(numeric.min()),
                        "max": float(numeric.max()),
                        "mean": float(numeric.mean()),
                        "median": float(numeric.median()),
                        "std": float(numeric.std()),
                        "q25": float(numeric.quantile(0.25)),
                        "q75": float(numeric.quantile(0.75)),
                        "skewness": float(numeric.skew()),
                    })

            dataset.data_profile = profile
            dataset.sample_rows = json.loads(df.head(50).to_json(orient="records"))

            # Save Parquet snapshot
            import os
            from django.conf import settings
            snapshot_dir = os.path.join(settings.MEDIA_ROOT, "datasets", "snapshots")
            os.makedirs(snapshot_dir, exist_ok=True)
            parquet_path = os.path.join(snapshot_dir, f"{dataset_id}.parquet")
            df.to_parquet(parquet_path, index=False)
            dataset.snapshot_file = f"datasets/snapshots/{dataset_id}.parquet"

            dataset.status = Dataset.Status.READY
            dataset.save()
            logger.info(f"Dataset {dataset_id} ingested: {len(df)} rows, {len(df.columns)} cols")

        except Exception as exc:
            from .models import Dataset
            try:
                dataset = Dataset.objects.get(id=dataset_id)
                dataset.status = Dataset.Status.FAILED
                dataset.error_message = str(exc)
                dataset.save(update_fields=["status", "error_message"])
            except Exception:
                pass
            logger.error(f"Ingestion failed for dataset {dataset_id}: {exc}")
            raise self.retry(exc=exc)


@shared_task
def run_scheduled_pipeline_task(scheduled_pipeline_id: str, schema_name: str):
    """Triggered by Celery Beat for scheduled pipeline runs."""
    with schema_context(schema_name):
        from .models import ScheduledPipeline, PipelineRun
        from django.utils import timezone
        from django_tenants.utils import get_tenant_model

        sched = ScheduledPipeline.objects.get(id=scheduled_pipeline_id)
        if not sched.is_active:
            return

        run = PipelineRun.objects.create(
            dataset=sched.dataset,
            name=f"Scheduled: {sched.name}",
            created_by=sched.created_by,
        )
        run_pipeline_task.delay(str(run.id), schema_name)

        sched.last_run_at = timezone.now()
        sched.save(update_fields=["last_run_at"])
