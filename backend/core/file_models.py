"""
core/file_models.py
Models for managing uploaded files with versioning outside the project directory.
"""

from django.db import models
from django.contrib.auth import get_user_model
from core.models import BaseModel
from pathlib import Path
import os

User = get_user_model()


class FileVersion(BaseModel):
    """
    Tracks a specific version of an uploaded file.
    Supports versioning - keeping history of file changes.
    """
    
    class FileType(models.TextChoices):
        CSV = "csv", "CSV File"
        EXCEL = "excel", "Excel File"
        JSON = "json", "JSON File"
        PARQUET = "parquet", "Parquet File"
        IMAGE = "image", "Image File"
        OTHER = "other", "Other File"
    
    # File identification
    original_filename = models.CharField(max_length=255)
    file_type = models.CharField(max_length=20, choices=FileType.choices, default=FileType.OTHER)
    
    # Storage path (relative to EXTERNAL_STORAGE_ROOT/media)
    # e.g., "uploads/datasets/dataset_123/v1/data.csv"
    storage_path = models.CharField(
        max_length=500,
        unique=True,
        help_text="Relative path from EXTERNAL_STORAGE_ROOT/media"
    )
    
    # Metadata
    file_size_bytes = models.BigIntegerField(default=0)
    mime_type = models.CharField(max_length=100, blank=True)
    
    # Versioning
    version_number = models.PositiveIntegerField(default=1)
    checksum = models.CharField(max_length=64, blank=True)  # SHA256 hash
    
    # Parent reference (what this file belongs to)
    content_type = models.CharField(
        max_length=50,
        choices=[
            ("dataset", "Dataset"),
            ("pipeline_run", "Pipeline Run"),
            ("avatar", "User Avatar"),
            ("report", "Report"),
        ]
    )
    object_id = models.CharField(max_length=100)  # UUID or ID of the object
    
    # Metadata about the file
    description = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_files"
    )
    
    # Status tracking
    is_active = models.BooleanField(default=True)
    is_archived = models.BooleanField(default=False)
    
    # Row/Column count for dataset files
    row_count = models.PositiveIntegerField(null=True, blank=True)
    column_count = models.PositiveIntegerField(null=True, blank=True)
    
    # Analysis metadata
    analysis_metadata = models.JSONField(default=dict, blank=True)
    
    class Meta:
        ordering = ["-version_number", "-created_at"]
        indexes = [
            models.Index(fields=["content_type", "object_id"]),
            models.Index(fields=["-created_at"]),
        ]
        verbose_name = "File Version"
    
    def __str__(self):
        return f"{self.original_filename} (v{self.version_number})"
    
    @property
    def full_path(self):
        """Get absolute path to the file."""
        from django.conf import settings
        return settings.EXTERNAL_STORAGE_ROOT / "media" / self.storage_path
    
    @property
    def file_exists(self):
        """Check if file exists on disk."""
        return os.path.exists(self.full_path)
    
    def get_download_url(self):
        """Generate download URL for the file."""
        return f"/media/{self.storage_path}"
    
    def delete_file(self):
        """Delete the physical file from storage."""
        if self.file_exists:
            os.remove(self.full_path)


class FileVersionHistory(BaseModel):
    """
    Audit trail for file versions - tracks who changed what and when.
    """
    
    class Action(models.TextChoices):
        CREATED = "created", "File Created"
        UPDATED = "updated", "File Updated"
        RESTORED = "restored", "Version Restored"
        DELETED = "deleted", "Version Deleted"
        ARCHIVED = "archived", "File Archived"
        DOWNLOADED = "downloaded", "File Downloaded"
    
    file_version = models.ForeignKey(
        FileVersion,
        on_delete=models.CASCADE,
        related_name="history"
    )
    action = models.CharField(max_length=20, choices=Action.choices)
    description = models.TextField(blank=True)
    performed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )
    
    # Context
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    change_details = models.JSONField(default=dict, blank=True)  # Track what changed
    
    class Meta:
        ordering = ["-created_at"]
        verbose_name = "File Version History"
    
    def __str__(self):
        return f"{self.file_version.original_filename} - {self.action}"


class StorageQuota(BaseModel):
    """
    Track storage usage per tenant/organization.
    """
    tenant = models.OneToOneField(
        "tenants.Tenant",
        on_delete=models.CASCADE,
        related_name="storage_quota"
    )
    
    # Quota settings (in bytes)
    quota_limit = models.BigIntegerField(
        default=10 * 1024 * 1024 * 1024,  # 10GB default
        help_text="Maximum storage allowed in bytes"
    )
    quota_used = models.BigIntegerField(
        default=0,
        help_text="Currently used storage in bytes"
    )
    
    # Archive settings
    auto_archive_days = models.PositiveIntegerField(
        default=365,
        help_text="Auto-archive files older than N days"
    )
    
    # Cleanup
    last_cleanup_at = models.DateTimeField(null=True, blank=True)
    
    class Meta:
        verbose_name = "Storage Quota"
    
    def __str__(self):
        used_gb = self.quota_used / (1024 ** 3)
        limit_gb = self.quota_limit / (1024 ** 3)
        return f"{used_gb:.2f}GB / {limit_gb:.2f}GB"
    
    @property
    def quota_percentage(self):
        """Get percentage of quota used."""
        if self.quota_limit == 0:
            return 0
        return (self.quota_used / self.quota_limit) * 100
    
    @property
    def is_quota_exceeded(self):
        """Check if quota is exceeded."""
        return self.quota_used > self.quota_limit
    
    def update_quota(self):
        """Recalculate quota usage from files."""
        from django.db.models import Sum
        
        tenant_files = FileVersion.objects.filter(
            # Filter by tenant if applicable
        )
        
        total_size = tenant_files.aggregate(
            total=Sum('file_size_bytes')
        )['total'] or 0
        
        self.quota_used = total_size
        self.save(update_fields=['quota_used'])
        
        return self.quota_used
