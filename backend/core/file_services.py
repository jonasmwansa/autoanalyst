"""
core/file_services.py
Services for managing file uploads with automatic versioning capabilities.
Stores files in external storage (EXTERNAL_STORAGE_ROOT/media) outside the project.
"""

import hashlib
import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.utils import timezone

from core.file_models import FileVersion, FileVersionHistory, StorageQuota

User = get_user_model()


class FileStorageService:
    """
    Manages file storage and versioning.
    - Save files to external storage (D:\JONAS\PROJECTS\analyticore_storage\media)
    - Track versions of files
    - Manage file quotas
    - Cleanup old versions
    """
    
    @staticmethod
    def calculate_checksum(file_obj, algorithm='sha256'):
        """
        Calculate checksum of a file for version detection.
        
        Args:
            file_obj: Django UploadedFile or file-like object
            algorithm: Hash algorithm (default: sha256)
        
        Returns:
            str: Hex digest of the file
        """
        hasher = hashlib.new(algorithm)
        
        # Reset file pointer to beginning
        if hasattr(file_obj, 'seek'):
            file_obj.seek(0)
        
        # Read in chunks
        chunk_size = 8192
        while True:
            chunk = file_obj.read(chunk_size)
            if not chunk:
                break
            hasher.update(chunk)
        
        # Reset pointer again
        if hasattr(file_obj, 'seek'):
            file_obj.seek(0)
        
        return hasher.hexdigest()
    
    @staticmethod
    def save_file(
        file_obj,
        content_type,
        object_id,
        uploaded_by=None,
        description="",
        row_count=None,
        column_count=None,
        analysis_metadata=None,
        auto_version=True
    ):
        """
        Save a file to external storage with automatic versioning.
        
        Args:
            file_obj: Django UploadedFile
            content_type: Type of object storing file (e.g., 'dataset', 'pipeline_run')
            object_id: ID of the object storing file (UUID or int)
            uploaded_by: User uploading the file
            description: File description
            row_count: Number of rows (for datasets)
            column_count: Number of columns (for datasets)
            analysis_metadata: Additional metadata dict
            auto_version: If True, increment version if content changed
        
        Returns:
            FileVersion: Created FileVersion object
        """
        # Determine file type
        original_filename = file_obj.name
        file_ext = Path(original_filename).suffix.lstrip('.').lower()
        
        file_type_mapping = {
            'csv': FileVersion.FileType.CSV,
            'xls': FileVersion.FileType.EXCEL,
            'xlsx': FileVersion.FileType.EXCEL,
            'json': FileVersion.FileType.JSON,
            'parquet': FileVersion.FileType.PARQUET,
            'png': FileVersion.FileType.IMAGE,
            'jpg': FileVersion.FileType.IMAGE,
            'jpeg': FileVersion.FileType.IMAGE,
            'gif': FileVersion.FileType.IMAGE,
        }
        file_type = file_type_mapping.get(file_ext, FileVersion.FileType.OTHER)
        
        # Calculate checksum
        checksum = FileStorageService.calculate_checksum(file_obj)
        
        # Check if file content already exists (same checksum)
        existing_version = FileVersion.objects.filter(
            content_type=content_type,
            object_id=str(object_id),
            checksum=checksum,
            is_active=True
        ).first()
        
        if existing_version and not auto_version:
            # Same file already exists, return it
            return existing_version
        
        # Determine version number
        last_version = FileVersion.objects.filter(
            content_type=content_type,
            object_id=str(object_id)
        ).order_by('-version_number').first()
        
        next_version = (last_version.version_number + 1) if last_version else 1
        
        # Create storage path: uploads/{content_type}/{object_id}/v{version}/filename
        storage_dir = Path(
            "uploads"
        ) / content_type / str(object_id) / f"v{next_version}"
        
        full_storage_dir = settings.EXTERNAL_STORAGE_ROOT / "media" / storage_dir
        full_storage_dir.mkdir(parents=True, exist_ok=True)
        
        # Save file
        storage_path_relative = str(storage_dir / original_filename).replace('\\', '/')
        full_file_path = settings.EXTERNAL_STORAGE_ROOT / "media" / storage_path_relative
        
        # Write file to disk
        with open(full_file_path, 'wb') as destination:
            for chunk in file_obj.chunks():
                destination.write(chunk)
        
        # Get file size
        file_size = os.path.getsize(full_file_path)
        
        # Create FileVersion record
        file_version = FileVersion.objects.create(
            original_filename=original_filename,
            file_type=file_type,
            storage_path=storage_path_relative,
            file_size_bytes=file_size,
            mime_type=file_obj.content_type or '',
            version_number=next_version,
            checksum=checksum,
            content_type=content_type,
            object_id=str(object_id),
            description=description,
            uploaded_by=uploaded_by,
            row_count=row_count,
            column_count=column_count,
            analysis_metadata=analysis_metadata or {}
        )
        
        # Create history record
        FileVersionHistory.objects.create(
            file_version=file_version,
            action=FileVersionHistory.Action.CREATED,
            performed_by=uploaded_by,
            description=f"Created version {next_version}"
        )
        
        # Mark previous versions as inactive if auto_version
        if auto_version and last_version:
            FileVersion.objects.filter(
                content_type=content_type,
                object_id=str(object_id),
                version_number__lt=next_version
            ).update(is_active=False)
        
        # Update storage quota
        StorageQuota.objects.filter(pk=1).update(
            quota_used=FileVersion.objects.aggregate(
                total=Sum('file_size_bytes')
            )['total'] or 0
        )
        
        return file_version
    
    @staticmethod
    def get_latest_version(content_type, object_id):
        """Get the latest active version of a file."""
        return FileVersion.objects.filter(
            content_type=content_type,
            object_id=str(object_id),
            is_active=True
        ).order_by('-version_number').first()
    
    @staticmethod
    def get_all_versions(content_type, object_id):
        """Get all versions of a file (active and inactive)."""
        return FileVersion.objects.filter(
            content_type=content_type,
            object_id=str(object_id)
        ).order_by('-version_number')
    
    @staticmethod
    def restore_version(file_version_id, restored_by=None):
        """
        Restore a previous version as the active version.
        Creates a new version entry pointing to the old file.
        
        Args:
            file_version_id: ID of FileVersion to restore
            restored_by: User restoring the version
        
        Returns:
            FileVersion: New FileVersion with restored content
        """
        old_version = FileVersion.objects.get(id=file_version_id)
        
        # Copy the old file to a new version
        old_file_path = old_version.full_path
        
        if not old_version.file_exists:
            raise FileNotFoundError(f"Original file not found: {old_file_path}")
        
        # Get next version number
        last_version = FileVersion.objects.filter(
            content_type=old_version.content_type,
            object_id=old_version.object_id
        ).order_by('-version_number').first()
        
        next_version = (last_version.version_number + 1) if last_version else 1
        
        # Create new storage path
        storage_dir = Path(
            "uploads"
        ) / old_version.content_type / old_version.object_id / f"v{next_version}"
        
        full_storage_dir = settings.EXTERNAL_STORAGE_ROOT / "media" / storage_dir
        full_storage_dir.mkdir(parents=True, exist_ok=True)
        
        # Copy file
        storage_path_relative = str(storage_dir / old_version.original_filename).replace('\\', '/')
        new_file_path = settings.EXTERNAL_STORAGE_ROOT / "media" / storage_path_relative
        
        shutil.copy2(str(old_file_path), str(new_file_path))
        file_size = os.path.getsize(new_file_path)
        
        # Create new FileVersion record
        restored_version = FileVersion.objects.create(
            original_filename=old_version.original_filename,
            file_type=old_version.file_type,
            storage_path=storage_path_relative,
            file_size_bytes=file_size,
            mime_type=old_version.mime_type,
            version_number=next_version,
            checksum=old_version.checksum,
            content_type=old_version.content_type,
            object_id=old_version.object_id,
            description=old_version.description,
            uploaded_by=restored_by or old_version.uploaded_by,
            row_count=old_version.row_count,
            column_count=old_version.column_count,
            analysis_metadata=old_version.analysis_metadata
        )
        
        # Mark previous versions as inactive
        FileVersion.objects.filter(
            content_type=old_version.content_type,
            object_id=old_version.object_id,
            version_number__lt=next_version
        ).update(is_active=False)
        
        # Create history
        FileVersionHistory.objects.create(
            file_version=restored_version,
            action=FileVersionHistory.Action.RESTORED,
            performed_by=restored_by,
            description=f"Restored from version {old_version.version_number}"
        )
        
        return restored_version
    
    @staticmethod
    def delete_version(file_version_id, deleted_by=None, keep_file=False):
        """
        Delete a specific version.
        
        Args:
            file_version_id: ID of FileVersion to delete
            deleted_by: User deleting the version
            keep_file: If True, keep file on disk but mark as deleted in DB
        
        Returns:
            bool: True if successful
        """
        file_version = FileVersion.objects.get(id=file_version_id)
        
        # Create history for deletion
        FileVersionHistory.objects.create(
            file_version=file_version,
            action=FileVersionHistory.Action.DELETED,
            performed_by=deleted_by,
            description=f"Deleted version {file_version.version_number}"
        )
        
        # Delete file from disk if not keeping
        if not keep_file and file_version.file_exists:
            file_version.delete_file()
        
        # Delete DB record
        file_version.delete()
        
        return True
    
    @staticmethod
    def auto_archive_old_files(days=365, archived_by=None):
        """
        Auto-archive files older than specified days.
        
        Args:
            days: Archive files older than N days
            archived_by: User performing archive operation
        
        Returns:
            int: Number of files archived
        """
        cutoff_date = timezone.now() - timedelta(days=days)
        
        old_files = FileVersion.objects.filter(
            created_at__lt=cutoff_date,
            is_archived=False
        )
        
        count = old_files.update(is_archived=True)
        
        # Create history records
        for file_version in old_files:
            FileVersionHistory.objects.create(
                file_version=file_version,
                action=FileVersionHistory.Action.ARCHIVED,
                performed_by=archived_by,
                description=f"Auto-archived old file"
            )
        
        return count
    
    @staticmethod
    def cleanup_archived_files(keep_archived_days=90):
        """
        Permanently delete archived files older than specified days.
        
        Args:
            keep_archived_days: Keep archived files for N days before deletion
        
        Returns:
            int: Number of files deleted
        """
        cutoff_date = timezone.now() - timedelta(days=keep_archived_days)
        
        archived_files = FileVersion.objects.filter(
            is_archived=True,
            updated_at__lt=cutoff_date
        )
        
        count = archived_files.count()
        
        # Delete files from disk and DB
        for file_version in archived_files:
            if file_version.file_exists:
                file_version.delete_file()
            file_version.delete()
        
        return count
