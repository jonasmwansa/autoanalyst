"""
test_file_versioning.py
Test script for file versioning system.

Run with:
    python manage.py test core.tests.test_file_versioning
"""

from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.file_models import FileVersion, FileVersionHistory, StorageQuota
from core.file_services import FileStorageService

User = get_user_model()


class FileStorageServiceTestCase(TestCase):
    """Test cases for FileStorageService."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
    
    def create_test_file(self, filename='test.csv', content=b'col1,col2\n1,2\n3,4'):
        """Create a test uploaded file."""
        return SimpleUploadedFile(
            name=filename,
            content=content,
            content_type='text/csv'
        )
    
    def test_save_file_basic(self):
        """Test saving a file with FileStorageService."""
        file_obj = self.create_test_file()
        
        file_version = FileStorageService.save_file(
            file_obj=file_obj,
            content_type='dataset',
            object_id='dataset-123',
            uploaded_by=self.user,
            description='Test dataset',
            row_count=2,
            column_count=2
        )
        
        # Assert file was created
        self.assertIsNotNone(file_version)
        self.assertEqual(file_version.original_filename, 'test.csv')
        self.assertEqual(file_version.version_number, 1)
        self.assertEqual(file_version.content_type, 'dataset')
        self.assertEqual(file_version.object_id, 'dataset-123')
        self.assertEqual(file_version.row_count, 2)
        self.assertEqual(file_version.column_count, 2)
        self.assertTrue(file_version.is_active)
        self.assertFalse(file_version.is_archived)
        
        # Assert file exists on disk
        self.assertTrue(file_version.file_exists)
        
        # Assert history created
        history = FileVersionHistory.objects.filter(file_version=file_version)
        self.assertEqual(history.count(), 1)
        self.assertEqual(history.first().action, FileVersionHistory.Action.CREATED)
    
    def test_automatic_versioning(self):
        """Test automatic versioning when file content changes."""
        # Upload v1
        file_v1 = self.create_test_file(content=b'col1,col2\n1,2')
        version1 = FileStorageService.save_file(
            file_obj=file_v1,
            content_type='dataset',
            object_id='dataset-456',
            uploaded_by=self.user
        )
        self.assertEqual(version1.version_number, 1)
        self.assertTrue(version1.is_active)
        
        # Upload v2 with different content
        file_v2 = self.create_test_file(content=b'col1,col2,col3\n1,2,3')
        version2 = FileStorageService.save_file(
            file_obj=file_v2,
            content_type='dataset',
            object_id='dataset-456',
            uploaded_by=self.user
        )
        self.assertEqual(version2.version_number, 2)
        self.assertTrue(version2.is_active)
        
        # Check v1 is now inactive
        version1.refresh_from_db()
        self.assertFalse(version1.is_active)
        
        # Both versions should exist
        versions = FileStorageService.get_all_versions('dataset', 'dataset-456')
        self.assertEqual(versions.count(), 2)
    
    def test_duplicate_file_detection(self):
        """Test that uploading same file twice doesn't create new version."""
        file_obj = self.create_test_file(content=b'same content')
        
        # Upload file
        version1 = FileStorageService.save_file(
            file_obj=file_obj,
            content_type='dataset',
            object_id='dataset-789',
            uploaded_by=self.user,
            auto_version=True
        )
        
        # Reset file pointer
        file_obj.seek(0)
        
        # Upload same file again
        version2 = FileStorageService.save_file(
            file_obj=file_obj,
            content_type='dataset',
            object_id='dataset-789',
            uploaded_by=self.user,
            auto_version=False
        )
        
        # Should return same version (same checksum)
        self.assertEqual(version1.id, version2.id)
        self.assertEqual(version1.checksum, version2.checksum)
    
    def test_get_latest_version(self):
        """Test retrieving latest active version."""
        # Save multiple versions
        for i in range(3):
            file_obj = self.create_test_file(
                content=f'version {i}'.encode()
            )
            FileStorageService.save_file(
                file_obj=file_obj,
                content_type='dataset',
                object_id='dataset-latest',
                uploaded_by=self.user
            )
        
        # Get latest
        latest = FileStorageService.get_latest_version('dataset', 'dataset-latest')
        self.assertEqual(latest.version_number, 3)
        self.assertTrue(latest.is_active)
    
    def test_restore_version(self):
        """Test restoring a previous version."""
        # Create multiple versions
        for i in range(2):
            file_obj = self.create_test_file(
                content=f'version {i}'.encode()
            )
            FileStorageService.save_file(
                file_obj=file_obj,
                content_type='dataset',
                object_id='dataset-restore',
                uploaded_by=self.user
            )
        
        # Get first version
        old_version = FileVersion.objects.filter(
            content_type='dataset',
            object_id='dataset-restore',
            version_number=1
        ).first()
        
        # Restore it
        restored = FileStorageService.restore_version(
            file_version_id=old_version.id,
            restored_by=self.user
        )
        
        # Should create v3
        self.assertEqual(restored.version_number, 3)
        self.assertTrue(restored.is_active)
        
        # History should show restore action
        history = FileVersionHistory.objects.filter(
            file_version=restored,
            action=FileVersionHistory.Action.RESTORED
        )
        self.assertEqual(history.count(), 1)
    
    def test_delete_version(self):
        """Test deleting a file version."""
        file_obj = self.create_test_file()
        file_version = FileStorageService.save_file(
            file_obj=file_obj,
            content_type='dataset',
            object_id='dataset-delete',
            uploaded_by=self.user
        )
        
        file_id = file_version.id
        
        # Delete it
        FileStorageService.delete_version(
            file_version_id=file_id,
            deleted_by=self.user
        )
        
        # Should not exist
        self.assertFalse(
            FileVersion.objects.filter(id=file_id).exists()
        )
    
    def test_archive_functionality(self):
        """Test archiving files."""
        file_obj = self.create_test_file()
        file_version = FileStorageService.save_file(
            file_obj=file_obj,
            content_type='dataset',
            object_id='dataset-archive',
            uploaded_by=self.user
        )
        
        # Archive it
        file_version.is_archived = True
        file_version.save()
        
        # File should still exist on disk
        self.assertTrue(file_version.file_exists)
        
        # Should not appear in active versions
        latest = FileStorageService.get_latest_version(
            'dataset',
            'dataset-archive'
        )
        self.assertIsNone(latest)


class FileVersionHistoryTestCase(TestCase):
    """Test cases for file version history tracking."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.user = User.objects.create_user(
            username='testuser2',
            email='test2@example.com',
            password='testpass123'
        )
    
    def test_history_audit_trail(self):
        """Test complete history audit trail."""
        file_obj = SimpleUploadedFile(
            name='audit_test.csv',
            content=b'test',
            content_type='text/csv'
        )
        
        file_version = FileStorageService.save_file(
            file_obj=file_obj,
            content_type='dataset',
            object_id='audit-123',
            uploaded_by=self.user
        )
        
        # Check history
        history = FileVersionHistory.objects.filter(
            file_version=file_version
        )
        self.assertEqual(history.count(), 1)
        self.assertEqual(history.first().performed_by, self.user)
        self.assertEqual(history.first().action, FileVersionHistory.Action.CREATED)


class FileVersionDownloadTest(TestCase):
    """Test download URL generation."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser3',
            email='test3@example.com',
            password='testpass123'
        )
    
    def test_download_url(self):
        """Test download URL generation."""
        file_obj = SimpleUploadedFile(
            name='download_test.csv',
            content=b'test',
            content_type='text/csv'
        )
        
        file_version = FileStorageService.save_file(
            file_obj=file_obj,
            content_type='dataset',
            object_id='download-123',
            uploaded_by=self.user
        )
        
        url = file_version.get_download_url()
        self.assertIsNotNone(url)
        self.assertTrue(url.startswith('/media/'))
        self.assertIn('download_test.csv', url)


class FileVersionIntegrationExample:
    """
    Example usage of file versioning in a real application.
    
    This is not a test case but demonstrates how to use the system
    in actual view code or Celery tasks.
    """
    
    @staticmethod
    def example_dataset_upload(request, dataset_id):
        """Example: Handle dataset file upload."""
        from django.http import JsonResponse
        
        if 'file' not in request.FILES:
            return JsonResponse({'error': 'No file provided'}, status=400)
        
        file_obj = request.FILES['file']
        
        # Save with automatic versioning
        file_version = FileStorageService.save_file(
            file_obj=file_obj,
            content_type='dataset',
            object_id=dataset_id,
            uploaded_by=request.user,
            description=f"Uploaded by {request.user.username}",
            row_count=1000,  # Would normally come from CSV analysis
            column_count=10
        )
        
        return JsonResponse({
            'status': 'success',
            'file_id': file_version.id,
            'version': file_version.version_number,
            'download_url': file_version.get_download_url()
        })
    
    @staticmethod
    def example_get_all_versions(dataset_id):
        """Example: Get all versions of a dataset."""
        versions = FileStorageService.get_all_versions('dataset', dataset_id)
        
        result = []
        for v in versions:
            result.append({
                'version': v.version_number,
                'filename': v.original_filename,
                'size': v.file_size_bytes,
                'uploaded': v.created_at.isoformat(),
                'by': v.uploaded_by.username if v.uploaded_by else 'Unknown',
                'is_active': v.is_active
            })
        
        return result
    
    @staticmethod
    def example_restore_version(version_id, user):
        """Example: Restore a previous version."""
        restored = FileStorageService.restore_version(version_id, restored_by=user)
        
        return {
            'status': 'restored',
            'new_version': restored.version_number,
            'original_filename': restored.original_filename
        }


# Run these tests:
# python manage.py test core.tests.test_file_versioning
