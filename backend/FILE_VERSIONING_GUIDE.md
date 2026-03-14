"""
FILE VERSIONING SYSTEM - Integration Guide

This guide covers the file versioning system for AutoAnalyst, which stores
uploaded files in external storage (D:\JONAS\PROJECTS\analyticore_storage\media)
outside the project directory.
"""

# ============================================================================
# 1. FILE STORAGE STRUCTURE
# ============================================================================

"""
External Storage Layout:
D:\JONAS\PROJECTS\analyticore_storage\
├── media/
│   └── uploads/
│       ├── datasets/
│       │   └── {dataset_id}/v1/, v2/, v3/...
│       │       ├── data.csv
│       │       └── data_transformed.parquet
│       ├── pipeline_run/
│       │   └── {run_id}/v1/, v2/...
│       │       └── results.json
│       ├── avatars/
│       │   └── {user_id}/v1/, v2/...
│       │       └── avatar.jpg
│       └── report/
│           └── {report_id}/v1/, v2/...
│               └── report.pdf
└── logs/
    ├── file_operations.log
    └── migrations.log

Key Features:
- Files versioned with v1, v2, v3... directories
- Each version tracked in FileVersion model
- Audit trail in FileVersionHistory model
- Storage quotas per tenant in StorageQuota model
"""

# ============================================================================
# 2. DATABASE MODELS
# ============================================================================

"""
Core file versioning models in core/file_models.py:

1. FileVersion
   - Tracks individual file versions
   - Stores: filename, path, size, checksum, version_number
   - Metadata: row_count, column_count, analysis_metadata
   - Status: is_active, is_archived
   
2. FileVersionHistory
   - Audit trail for all file operations
   - Actions: CREATED, UPDATED, RESTORED, DELETED, ARCHIVED, DOWNLOADED
   - Tracks: who did it, when, IP address, what changed
   
3. StorageQuota
   - Per-tenant storage limits
   - Tracks: quota_limit, quota_used, quota_percentage
   - Auto-archive settings: auto_archive_days
"""

# ============================================================================
# 3. API ENDPOINTS
# ============================================================================

"""
File Management Endpoints:

POST /api/files/
  Upload a new file with automatic versioning
  Parameters:
    - file: The file to upload (required)
    - content_type: 'dataset' | 'pipeline_run' | 'avatar' | 'report' (required)
    - object_id: UUID or ID of the object (required)
    - description: Optional file description
    - row_count: Optional number of rows
    - column_count: Optional number of columns
    - analysis_metadata: Optional dict with analysis info
  
  Example:
    curl -X POST http://localhost:8000/api/files/ \
      -H "Authorization: Bearer {token}" \
      -F "file=@data.csv" \
      -F "content_type=dataset" \
      -F "object_id=550e8400-e29b-41d4-a716-446655440000" \
      -F "description=Customer data from Q1 2024" \
      -F "row_count=10000" \
      -F "column_count=15"

GET /api/files/
  List all files (with pagination)
  Query parameters:
    - content_type: Filter by type
    - is_active: Filter by active status
    - is_archived: Filter by archive status
  
  Example:
    curl http://localhost:8000/api/files/?content_type=dataset \
      -H "Authorization: Bearer {token}"

GET /api/files/{id}/
  Get details of a specific file version
  
  Example:
    curl http://localhost:8000/api/files/123/ \
      -H "Authorization: Bearer {token}"

GET /api/files/{id}/download/
  Download the file
  Returns: File as binary attachment
  
  Example:
    curl http://localhost:8000/api/files/123/download/ \
      -H "Authorization: Bearer {token}" \
      -o downloaded_file.csv

GET /api/files/{id}/versions/
  Get all versions of a file (active and inactive)
  
  Example:
    curl http://localhost:8000/api/files/123/versions/ \
      -H "Authorization: Bearer {token}"

POST /api/files/{id}/restore/
  Restore a previous version as the active version
  Creates a copy of the old version as a new version
  
  Example:
    curl -X POST http://localhost:8000/api/files/123/restore/ \
      -H "Authorization: Bearer {token}"

POST /api/files/{id}/archive/
  Archive a file version (soft delete)
  File remains on disk but marked as archived
  
  Example:
    curl -X POST http://localhost:8000/api/files/123/archive/ \
      -H "Authorization: Bearer {token}"

DELETE /api/files/{id}/
  Permanently delete a file version
  Removes file from disk and database
  
  Example:
    curl -X DELETE http://localhost:8000/api/files/123/ \
      -H "Authorization: Bearer {token}"

GET /api/files/by_object/?content_type=dataset&object_id=550e8400-e29b-41d4-a716-446655440000
  Get all versions for a specific object
  
  Example:
    curl http://localhost:8000/api/files/by_object/?content_type=dataset&object_id=550e8400 \
      -H "Authorization: Bearer {token}"

File History Endpoints:

GET /api/file-history/
  View audit trail for all file operations
  Queryable by file, action, user, date
  
  Example:
    curl http://localhost:8000/api/file-history/ \
      -H "Authorization: Bearer {token}"

GET /api/file-history/?file_version={id}
  Filter history by file
  
  Example:
    curl http://localhost:8000/api/file-history/?file_version=123 \
      -H "Authorization: Bearer {token}"

Storage Quota Endpoints:

GET /api/storage-quota/
  View storage quota for tenant
  Returns: quota_used, quota_limit, percentage, is_exceeded
  
  Example:
    curl http://localhost:8000/api/storage-quota/ \
      -H "Authorization: Bearer {token}"

POST /api/storage-quota/{id}/auto_archive/
  Auto-archive files older than N days
  Parameters:
    - days: Archive files older than N days (optional, default=quota.auto_archive_days)
  
  Example:
    curl -X POST http://localhost:8000/api/storage-quota/1/auto_archive/ \
      -H "Authorization: Bearer {token}" \
      -H "Content-Type: application/json" \
      -d '{"days": 365}'

POST /api/storage-quota/{id}/cleanup/
  Permanently delete archived files older than N days
  Parameters:
    - keep_archived_days: Keep archived files for N days (optional, default=90)
  
  Example:
    curl -X POST http://localhost:8000/api/storage-quota/1/cleanup/ \
      -H "Authorization: Bearer {token}" \
      -H "Content-Type: application/json" \
      -d '{"keep_archived_days": 90}'
"""

# ============================================================================
# 4. USAGE IN DJANGO CODE
# ============================================================================

"""
Using FileStorageService in views or tasks:

from core.file_services import FileStorageService
from core.file_models import FileVersion

# Save a file with automatic versioning
file_version = FileStorageService.save_file(
    file_obj=request.FILES['data'],
    content_type='dataset',
    object_id=dataset.id,
    uploaded_by=request.user,
    description='Customer dataset Q1 2024',
    row_count=10000,
    column_count=15,
    analysis_metadata={'source': 'salesforce', 'date_range': '2024-01-01 to 2024-03-31'}
)

# Get latest version of a file
latest = FileStorageService.get_latest_version('dataset', dataset_id)
file_path = latest.full_path  # Absolute path to file
download_url = latest.get_download_url()  # Relative URL

# Get all versions
all_versions = FileStorageService.get_all_versions('dataset', dataset_id)
for version in all_versions:
    print(f"v{version.version_number}: {version.original_filename} ({version.file_size_bytes} bytes)")

# Restore a previous version
restored = FileStorageService.restore_version(
    file_version_id=old_version.id,
    restored_by=request.user
)

# Delete a version
FileStorageService.delete_version(file_version_id=123, deleted_by=request.user)

# Auto-archive old files
count = FileStorageService.auto_archive_old_files(days=365, archived_by=request.user)

# Cleanup very old archived files
count = FileStorageService.cleanup_archived_files(keep_archived_days=90)
"""

# ============================================================================
# 5. URL CONFIGURATION
# ============================================================================

"""
Add file URLs to main app URLconf (autoanalyst/urls.py):

from django.urls import path, include

urlpatterns = [
    # ... existing patterns ...
    path('api/', include('core.file_urls')),
]

This makes file endpoints available at:
- /api/files/
- /api/file-history/
- /api/storage-quota/
"""

# ============================================================================
# 6. MIGRATIONS
# ============================================================================

"""
Create and apply migrations for file versioning models:

# 1. Create migration files
python manage.py makemigrations core

# 2. Apply to shared schema (used by all tenants)
python manage.py migrate_schemas --shared

# 3. Apply to individual tenant schemas
python manage.py migrate_schemas

# View migration status
python manage.py showmigrations core
"""

# ============================================================================
# 7. FEATURES
# ============================================================================

"""
Key Features of File Versioning System:

✅ Automatic Versioning:
   - Each new file upload increments version number
   - Previous versions kept in separate v1/, v2/, v3/ directories
   - SHA256 checksum detection prevents duplicate uploads

✅ Multi-Object Support:
   - Supports datasets, pipeline runs, user avatars, reports
   - Organize files by content type and object ID

✅ Audit Trail:
   - FileVersionHistory tracks all operations (create, update, restore, delete)
   - Records: who, what, when, from which IP, user agent
   - change_details JSON for tracking specific modifications

✅ Storage Quotas:
   - Per-tenant storage limits
   - Track quota usage in real-time
   - Alert when quota exceeded

✅ Automatic Archival:
   - Auto-archive files older than N days
   - Soft delete: files remain on disk but marked archived
   - Cleanup task to permanently delete very old archived files

✅ Metadata Tracking:
   - Store custom analysis metadata (row_count, column_count, etc.)
   - File size, mime type, checksum stored
   - Created/updated timestamps

✅ Security:
   - Requires authentication (IsAuthenticated permission)
   - Can track who uploaded and modified files
   - IP address logging for security audit

✅ Flexible Storage:
   - External storage path configurable via EXTERNAL_STORAGE_ROOT
   - Supports both local filesystem and cloud storage (S3)
   - Fallback mechanism for production environments
"""

# ============================================================================
# 8. INTEGRATION WITH DATASETS
# ============================================================================

"""
File versioning integrates with Dataset uploads:

When a user uploads a dataset file:

1. File stored in: media/uploads/datasets/{dataset_id}/v{n}/filename.csv

2. FileVersion record created with:
   - content_type='dataset'
   - object_id=str(dataset.id)
   - row_count, column_count from CSV analysis
   - analysis_metadata with column types, statistics

3. FileVersionHistory entry created (action='created')

4. Previous version of same dataset automatically set to is_active=False

When viewing dataset versions via API:
- GET /api/files/by_object/?content_type=dataset&object_id=abc123
- Returns list of all versions with metadata
- Users can download any version or restore previous versions

This allows tracking how datasets evolve through pipeline executions
"""

# ============================================================================
# 9. CONFIGURATION
# ============================================================================

"""
File versioning is configured in backend/.env:

EXTERNAL_STORAGE_ROOT=D:\JONAS\PROJECTS\analyticore_storage

And in backend/autoanalyst/settings.py:

EXTERNAL_STORAGE_ROOT = config(
    "EXTERNAL_STORAGE_ROOT",
    default=r"D:\JONAS\PROJECTS\analyticore_storage"
)

# Create directories on startup
from pathlib import Path
Path(EXTERNAL_STORAGE_ROOT / "media" / "uploads" / "datasets").mkdir(
    parents=True, exist_ok=True
)

In production, use AWS S3:

USE_S3 = config('USE_S3', default=False, cast=bool)
if USE_S3:
    AWS_STORAGE_BUCKET_NAME = config('AWS_STORAGE_BUCKET_NAME')
    # ... S3 configuration ...
else:
    MEDIA_ROOT = EXTERNAL_STORAGE_ROOT / "media"
    MEDIA_URL = "/media/"
"""

# ============================================================================
# 10. ADMIN INTERFACE
# ============================================================================

"""
File versioning models available in Django admin at /admin/:

1. File Versions
   - Browse all uploaded files across tenants
   - Filter by content_type, is_active, is_archived
   - View file metadata: size, checksum, row_count, column_count
   - Check if file exists on disk

2. File Version History
   - Complete audit trail of all file operations
   - Filter by action (created, updated, restored, deleted, etc.)
   - View who performed operation and from which IP

3. Storage Quotas
   - Monitor storage usage per tenant
   - Configure auto-archive thresholds
   - View last cleanup date

To register in admin (core/admin.py):

from django.contrib import admin
from core.file_models import FileVersion, FileVersionHistory, StorageQuota

@admin.register(FileVersion)
class FileVersionAdmin(admin.ModelAdmin):
    list_display = ('original_filename', 'content_type', 'version_number', 
                   'file_size_bytes', 'is_active', 'created_at')
    list_filter = ('content_type', 'is_active', 'is_archived', 'created_at')
    search_fields = ('original_filename', 'object_id')
    readonly_fields = ('checksum', 'created_at', 'updated_at')

@admin.register(FileVersionHistory)
class FileVersionHistoryAdmin(admin.ModelAdmin):
    list_display = ('file_version', 'action', 'performed_by', 'created_at')
    list_filter = ('action', 'created_at')
    search_fields = ('file_version__original_filename',)
    readonly_fields = ('created_at',)

@admin.register(StorageQuota)
class StorageQuotaAdmin(admin.ModelAdmin):
    list_display = ('tenant', 'quota_used_display', 'quota_limit_display', 
                   'quota_percentage', 'is_quota_exceeded')
    readonly_fields = ('quota_used', 'quota_percentage', 'is_quota_exceeded')
"""

# ============================================================================
# 11. CELERY TASKS FOR MAINTENANCE
# ============================================================================

"""
Create periodic tasks in backend/core/tasks.py:

from celery import shared_task
from core.file_services import FileStorageService
import logging

logger = logging.getLogger(__name__)

@shared_task
def auto_archive_old_files(days=365):
    '''Auto-archive files older than N days (run daily)'''
    count = FileStorageService.auto_archive_old_files(days=days)
    logger.info(f"Auto-archived {count} old files")
    return count

@shared_task
def cleanup_archived_files(keep_archived_days=90):
    '''Permanently delete archived files older than N days (run monthly)'''
    count = FileStorageService.cleanup_archived_files(keep_archived_days)
    logger.info(f"Cleaned up {count} archived files")
    return count

@shared_task
def update_storage_quotas():
    '''Update quota usage for all tenants (run hourly)'''
    from core.file_models import StorageQuota
    for quota in StorageQuota.objects.all():
        quota.update_quota()
    logger.info("Updated all storage quotas")

Then configure in celery beat schedule (settings.py):

from celery.schedules import crontab

CELERY_BEAT_SCHEDULE = {
    'auto-archive-files': {
        'task': 'core.tasks.auto_archive_old_files',
        'schedule': crontab(hour=2, minute=0),  # 2 AM daily
    },
    'cleanup-archived-files': {
        'task': 'core.tasks.cleanup_archived_files',
        'schedule': crontab(day_of_month=1, hour=3, minute=0),  # 1st of month
    },
    'update-storage-quotas': {
        'task': 'core.tasks.update_storage_quotas',
        'schedule': crontab(minute=0),  # Every hour
    },
}
"""

# ============================================================================
# 12. FRONTEND INTEGRATION
# ============================================================================

"""
Frontend components for file management:

1. File Upload Component
   - Select file → POST /api/files/
   - Show upload progress
   - Display file details after upload

2. File Versions List
   - GET /api/files/by_object/?content_type=dataset&object_id={id}
   - Show v1, v2, v3... with timestamps
   - Download, restore, archive buttons per version

3. Storage Quota Display
   - GET /api/storage-quota/
   - Show used/limit with progress bar
   - Warning when exceeded

4. Audit Trail Viewer
   - GET /api/file-history/?file_version={id}
   - Show who uploaded/modified/restored/deleted
   - Timeline of changes

Example React components in frontend/src/components/files/:
- FileUpload.jsx
- FileVersions.jsx
- StorageQuotaBar.jsx
- FileAuditTrail.jsx
"""

print(__doc__)
