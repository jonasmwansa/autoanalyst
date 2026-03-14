"""
SETUP GUIDE - File Versioning System

This document provides step-by-step instructions for setting up and using
the file versioning system in AutoAnalyst.
"""

# ============================================================================
# STEP 1: DATABASE MIGRATIONS
# ============================================================================

"""
Run Django migrations to create file versioning tables:

cd backend/

# Create migration files for core app models
python manage.py makemigrations core

# Apply migrations to shared schema (public schema for all tenants)
python manage.py migrate_schemas --shared

# Apply migrations to individual tenant schemas
python manage.py migrate_schemas

# Verify migrations were applied
python manage.py showmigrations core
  - Should show all migrations as [X] (applied)

Expected migrations created:
- 000X_initial.py (creates FileVersion, FileVersionHistory, StorageQuota tables)
"""

# ============================================================================
# STEP 2: UPDATE MAIN URL CONFIGURATION
# ============================================================================

"""
Add file URLs to main Django URLconf (backend/autoanalyst/urls.py):

OLD:
    from django.urls import path, include
    from django.conf import settings
    from django.conf.urls.static import static
    
    urlpatterns = [
        path('admin/', admin.site.urls),
        path('api/auth/', include('users.auth_urls')),
        # ... other routes ...
    ]

NEW:
    from django.urls import path, include
    from django.conf import settings
    from django.conf.urls.static import static
    
    urlpatterns = [
        path('admin/', admin.site.urls),
        path('api/auth/', include('users.auth_urls')),
        path('api/', include('core.file_urls')),  # ADD THIS LINE
        # ... other routes ...
    ]
    
    # Serve media files in development
    if settings.DEBUG:
        urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

File API endpoints now available:
- /api/files/                    - Upload and list files
- /api/files/{id}/               - Get file details
- /api/files/{id}/download/      - Download file
- /api/files/{id}/versions/      - Get all versions
- /api/files/{id}/restore/       - Restore previous version
- /api/file-history/             - View audit trail
- /api/storage-quota/            - View storage quotas
"""

# ============================================================================
# STEP 3: REGISTER MODELS IN DJANGO ADMIN
# ============================================================================

"""
Register file versioning models in admin (backend/core/admin.py):

At the top of the file, add:
    from core.file_admin import FileVersionAdmin, FileVersionHistoryAdmin, StorageQuotaAdmin

Or manually register each model:

    from django.contrib import admin
    from core.file_models import FileVersion, FileVersionHistory, StorageQuota
    from core.file_admin import FileVersionAdmin, FileVersionHistoryAdmin, StorageQuotaAdmin
    
    admin.site.register(FileVersion, FileVersionAdmin)
    admin.site.register(FileVersionHistory, FileVersionHistoryAdmin)
    admin.site.register(StorageQuota, StorageQuotaAdmin)

After registration, admin interfaces available at:
- /admin/core/fileversion/            - Browse all files
- /admin/core/fileversionhistory/     - View audit trail
- /admin/core/storagequota/           - Manage storage quotas
"""

# ============================================================================
# STEP 4: CREATE INITIAL STORAGE QUOTA
# ============================================================================

"""
Create default storage quota for tenant (run in Django shell):

python manage.py shell

Then run:
    from core.file_models import StorageQuota
    from tenants.models import Tenant
    
    # Get default/first tenant
    tenant = Tenant.objects.first()
    
    # Create storage quota (10GB limit)
    quota = StorageQuota.objects.create(
        tenant=tenant,
        quota_limit=10 * 1024 * 1024 * 1024,  # 10GB in bytes
        auto_archive_days=365  # Archive files after 1 year
    )
    
    print(f"Created quota: {quota}")

Or via Django admin:
1. Go to /admin/core/storagequota/
2. Click "Add Storage Quota"
3. Select tenant
4. Set quota_limit (default: 10GB = 10737418240 bytes)
5. Set auto_archive_days (default: 365)
6. Save

To edit quotas:
    quota = StorageQuota.objects.get(tenant=tenant)
    quota.quota_limit = 50 * 1024 * 1024 * 1024  # 50GB
    quota.save()
"""

# ============================================================================
# STEP 5: VERIFY EXTERNAL STORAGE CONFIGURATION
# ============================================================================

"""
Verify that external storage is properly configured:

1. Check backend/.env file:
   EXTERNAL_STORAGE_ROOT=D:\JONAS\PROJECTS\analyticore_storage

2. Verify directory structure exists:
   D:\JONAS\PROJECTS\analyticore_storage\
   ├── media\
   │   └── uploads\
   │       ├── datasets\
   │       ├── pipeline_run\
   │       ├── avatars\
   │       └── report\
   └── logs\

3. Check backend/autoanalyst/settings.py has:
   EXTERNAL_STORAGE_ROOT = config("EXTERNAL_STORAGE_ROOT", default=r"D:\JONAS\PROJECTS\analyticore_storage")
   MEDIA_ROOT = EXTERNAL_STORAGE_ROOT / "media"
   MEDIA_URL = "/media/"

4. Verify directories are writable:
   - Windows: Right-click folder → Properties → Security → Edit → Full Control
   - Linux: chmod 755 D:\JONAS\PROJECTS\analyticore_storage

5. Test by creating a file:
   python manage.py shell
   >>> from pathlib import Path
   >>> from django.conf import settings
   >>> test_path = settings.EXTERNAL_STORAGE_ROOT / "media" / "test.txt"
   >>> test_path.parent.mkdir(parents=True, exist_ok=True)
   >>> test_path.write_text("test")
   >>> test_path.exists()
   True
"""

# ============================================================================
# STEP 6: TEST FILE UPLOAD
# ============================================================================

"""
Test file upload functionality via API:

1. Get authentication token (assuming JWT):
   curl -X POST http://localhost:8000/api/auth/login/ \
     -H "Content-Type: application/json" \
     -d '{"username": "youruser", "password": "yourpass"}'
   
   Response:
   {"access": "eyJ0eXAiOiJKV1QiLC...", "refresh": "..."}

2. Upload a file:
   curl -X POST http://localhost:8000/api/files/ \
     -H "Authorization: Bearer {access_token}" \
     -F "file=@test.csv" \
     -F "content_type=dataset" \
     -F "object_id=dataset-123" \
     -F "description=Test upload" \
     -F "row_count=100" \
     -F "column_count=5"
   
   Response:
   {
     "id": 1,
     "original_filename": "test.csv",
     "version_number": 1,
     "file_size_bytes": 1024,
     "is_active": true,
     "created_at": "2024-01-15T10:30:00Z",
     "download_url": "/media/uploads/datasets/dataset-123/v1/test.csv"
   }

3. List files:
   curl http://localhost:8000/api/files/ \
     -H "Authorization: Bearer {access_token}"

4. Download file:
   curl http://localhost:8000/api/files/1/download/ \
     -H "Authorization: Bearer {access_token}" \
     -o downloaded_test.csv

5. Get all versions:
   curl http://localhost:8000/api/files/1/versions/ \
     -H "Authorization: Bearer {access_token}"

6. View audit trail:
   curl http://localhost:8000/api/file-history/ \
     -H "Authorization: Bearer {access_token}"
"""

# ============================================================================
# STEP 7: RUN TESTS
# ============================================================================

"""
Run file versioning tests:

cd backend/

# Run all file versioning tests
python manage.py test core.test_file_versioning

# Run specific test class
python manage.py test core.test_file_versioning.FileStorageServiceTestCase

# Run with verbose output
python manage.py test core.test_file_versioning -v 2

Expected output:
    test_save_file_basic ... ok
    test_automatic_versioning ... ok
    test_duplicate_file_detection ... ok
    test_get_latest_version ... ok
    test_restore_version ... ok
    test_delete_version ... ok
    test_archive_functionality ... ok
    test_history_audit_trail ... ok
    test_download_url ... ok
    
    Ran 9 tests in 0.XXXs
    OK
"""

# ============================================================================
# STEP 8: SETUP MAINTENANCE TASKS (OPTIONAL)
# ============================================================================

"""
Setup Celery jobs for automatic maintenance:

1. Create tasks in backend/core/tasks.py:

    from celery import shared_task
    from core.file_services import FileStorageService
    from core.file_models import StorageQuota
    import logging
    
    logger = logging.getLogger(__name__)
    
    @shared_task
    def auto_archive_old_files():
        '''Auto-archive files older than 1 year (run daily)'''
        count = FileStorageService.auto_archive_old_files(days=365)
        logger.info(f"Auto-archived {count} files")
        return {'archived': count}
    
    @shared_task
    def cleanup_archived_files():
        '''Delete archived files older than 90 days (run monthly)'''
        count = FileStorageService.cleanup_archived_files(keep_archived_days=90)
        logger.info(f"Cleaned up {count} files")
        return {'deleted': count}
    
    @shared_task
    def update_storage_quotas():
        '''Update quota usage for all tenants (run hourly)'''
        for quota in StorageQuota.objects.all():
            quota.update_quota()
        logger.info("Updated all storage quotas")

2. Configure in backend/autoanalyst/settings.py:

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

3. Start Celery Beat (scheduler):
    python manage.py celery beat

4. In another terminal, start Celery worker:
    python manage.py celery worker -l info
"""

# ============================================================================
# STEP 9: FRONTEND INTEGRATION (OPTIONAL)
# ============================================================================

"""
Create React components for file management:

1. FileUpload.jsx (handle file uploads)
2. FileVersions.jsx (show version history)
3. StorageQuotaBar.jsx (display storage usage)
4. FileAuditTrail.jsx (show who modified files)

Example: FileUpload.jsx

import React, { useState } from 'react';
import api from '../services/api';

export const FileUpload = ({ contentType, objectId, onSuccess }) => {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) return;

    setLoading(true);
    setError(null);

    const formData = new FormData();
    formData.append('file', file);
    formData.append('content_type', contentType);
    formData.append('object_id', objectId);
    formData.append('description', `Uploaded on ${new Date().toLocaleDateString()}`);

    try {
      const response = await api.post('/files/', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      
      onSuccess(response.data);
      setFile(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleUpload}>
      <input
        type="file"
        onChange={(e) => setFile(e.target.files[0])}
        disabled={loading}
      />
      <button type="submit" disabled={loading || !file}>
        {loading ? 'Uploading...' : 'Upload'}
      </button>
      {error && <div className="error">{error}</div>}
    </form>
  );
};

3. Example: FileVersions.jsx

import React, { useEffect, useState } from 'react';
import api from '../services/api';

export const FileVersions = ({ contentType, objectId }) => {
  const [versions, setVersions] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchVersions = async () => {
      try {
        const response = await api.get('/files/by_object/', {
          params: { content_type: contentType, object_id: objectId }
        });
        setVersions(response.data);
      } catch (err) {
        console.error('Failed to fetch versions', err);
      } finally {
        setLoading(false);
      }
    };

    fetchVersions();
  }, [contentType, objectId]);

  if (loading) return <div>Loading versions...</div>;

  return (
    <div className="file-versions">
      <h3>Version History</h3>
      <table>
        <thead>
          <tr>
            <th>Version</th>
            <th>Filename</th>
            <th>Size</th>
            <th>Uploaded</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {versions.map(v => (
            <tr key={v.id}>
              <td>v{v.version_number}</td>
              <td>{v.original_filename}</td>
              <td>{v.file_size_display}</td>
              <td>{new Date(v.created_at).toLocaleDateString()}</td>
              <td>
                <a href={v.download_url} download>Download</a>
                {!v.is_active && <button>Restore</button>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
"""

# ============================================================================
# STEP 10: TROUBLESHOOTING
# ============================================================================

"""
Common Issues and Solutions:

1. "File not found on disk" error
   - Check EXTERNAL_STORAGE_ROOT is set correctly in .env
   - Verify the directory exists: D:\JONAS\PROJECTS\analyticore_storage
   - Check file permissions on Windows (right-click → Properties → Security)
   
2. "Permission denied" when uploading
   - Windows: Run VS Code as Administrator
   - Windows: Check folder permissions (FULL CONTROL for your user)
   - Linux: chmod 755 directory
   - WSL: Check WSL permissions on Windows directory

3. "No such database table" error
   - Migrations not applied: python manage.py migrate_schemas
   - Migrations not created: python manage.py makemigrations core

4. API returns 401 Unauthorized
   - Authentication token expired or invalid
   - Include valid JWT token in Authorization header
   - Get new token via /api/auth/login/

5. Upload file but can't download
   - Check MEDIA_ROOT setting in settings.py
   - Verify MEDIA_URL is configured (/media/)
   - Ensure file actually saved: ls -la /path/to/file

6. Quota exceeded errors
   - Check current usage: /api/storage-quota/
   - Delete or archive old files
   - Increase quota_limit in admin

7. Files not appearing in admin
   - Ensure models registered in core/admin.py
   - Clear Django cache: python manage.py shell -c "from django.core.cache import cache; cache.clear()"
   - Restart Django server

8. Test file upload in Django shell:

    python manage.py shell
    
    from django.core.files.uploadedfile import SimpleUploadedFile
    from core.file_services import FileStorageService
    from django.contrib.auth import get_user_model
    
    User = get_user_model()
    user = User.objects.first()
    
    file_obj = SimpleUploadedFile(
        name='test.txt',
        content=b'test content',
        content_type='text/plain'
    )
    
    file_version = FileStorageService.save_file(
        file_obj=file_obj,
        content_type='dataset',
        object_id='test-123',
        uploaded_by=user
    )
    
    print(f"File saved: {file_version}")
    print(f"File exists: {file_version.file_exists}")
    print(f"Download URL: {file_version.get_download_url()}")
"""

# ============================================================================
# SUMMARY
# ============================================================================

"""
File Versioning System Setup Complete!

Now you can:
✅ Upload files with automatic versioning
✅ Track file history in audit trail
✅ Restore previous versions
✅ Archive old files
✅ Monitor storage quotas
✅ View usage in Django admin

Next Steps:
1. Run migrations: python manage.py migrate_schemas
2. Add URLs to main URLconf
3. Create storage quota in admin
4. Test file upload via API
5. Setup Celery maintenance tasks (optional)
6. Create frontend components (optional)

Documentation:
- FILE_VERSIONING_GUIDE.md - Complete integration guide
- core/file_models.py - Database models
- core/file_services.py - Business logic
- core/file_views.py - API endpoints
- core/file_serializers.py - Serializers
- core/file_admin.py - Admin interface
"""

print(__doc__)
