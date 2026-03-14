"""
core/file_views.py
API views for file management and versioning.
"""

from rest_framework import viewsets, status, serializers
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.permissions import IsAuthenticated

from django.shortcuts import get_object_or_404
from django.http import FileResponse, HttpResponse

from core.file_models import FileVersion, FileVersionHistory, StorageQuota
from core.file_serializers import (
    FileVersionSerializer,
    FileVersionListSerializer,
    FileVersionHistorySerializer,
    StorageQuotaSerializer
)
from core.file_services import FileStorageService


class FileVersionViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing file versions.
    
    Endpoints:
    - GET /api/files/ - List all files
    - POST /api/files/ - Upload a new file
    - GET /api/files/{id}/ - Get file details
    - DELETE /api/files/{id}/ - Delete a file version
    - GET /api/files/{id}/download/ - Download file
    - GET /api/files/{id}/versions/ - Get all versions
    - POST /api/files/{id}/restore/ - Restore previous version
    - POST /api/files/{id}/archive/ - Archive a file
    """
    
    parser_classes = (MultiPartParser, FormParser)
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Get files accessible to the current user."""
        # In a multi-tenant system, filter by tenant
        return FileVersion.objects.select_related('uploaded_by').order_by('-created_at')
    
    def get_serializer_class(self):
        """Use different serializers for different actions."""
        if self.action == 'list':
            return FileVersionListSerializer
        return FileVersionSerializer
    
    def create(self, request, *args, **kwargs):
        """
        Upload a new file.
        
        Parameters:
        - file: The file to upload
        - content_type: Type of object ('dataset', 'pipeline_run', 'avatar', 'report')
        - object_id: ID of the object this file belongs to
        - description: (Optional) File description
        - row_count: (Optional) Number of rows for datasets
        - column_count: (Optional) Number of columns for datasets
        """
        file_obj = request.FILES.get('file')
        content_type = request.data.get('content_type')
        object_id = request.data.get('object_id')
        
        if not file_obj or not content_type or not object_id:
            return Response(
                {'error': 'file, content_type, and object_id are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            file_version = FileStorageService.save_file(
                file_obj=file_obj,
                content_type=content_type,
                object_id=object_id,
                uploaded_by=request.user,
                description=request.data.get('description', ''),
                row_count=request.data.get('row_count'),
                column_count=request.data.get('column_count'),
                analysis_metadata=request.data.get('analysis_metadata', {})
            )
            
            serializer = self.get_serializer(file_version)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['get'])
    def download(self, request, pk=None):
        """Download the file."""
        file_version = self.get_object()
        
        if not file_version.file_exists:
            return Response(
                {'error': 'File not found on disk'},
                status=status.HTTP_404_NOT_FOUND
            )
        
        # Log download
        FileVersionHistory.objects.create(
            file_version=file_version,
            action=FileVersionHistory.Action.DOWNLOADED,
            performed_by=request.user,
            ip_address=self._get_client_ip(request),
            user_agent=request.META.get('HTTP_USER_AGENT', '')
        )
        
        # Return file
        file_obj = open(file_version.full_path, 'rb')
        response = FileResponse(file_obj)
        response['Content-Disposition'] = f'attachment; filename="{file_version.original_filename}"'
        return response
    
    @action(detail=True, methods=['get'])
    def versions(self, request, pk=None):
        """Get all versions of a file."""
        file_version = self.get_object()
        
        all_versions = FileStorageService.get_all_versions(
            file_version.content_type,
            file_version.object_id
        )
        
        serializer = FileVersionListSerializer(all_versions, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def restore(self, request, pk=None):
        """Restore a previous version as active."""
        file_version = self.get_object()
        
        try:
            restored_version = FileStorageService.restore_version(
                file_version.id,
                restored_by=request.user
            )
            
            serializer = self.get_serializer(restored_version)
            return Response(
                {
                    'message': f'Restored version {file_version.version_number}',
                    'restored_version': serializer.data
                },
                status=status.HTTP_200_OK
            )
        
        except FileNotFoundError as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def archive(self, request, pk=None):
        """Archive a file version."""
        file_version = self.get_object()
        
        file_version.is_archived = True
        file_version.save(update_fields=['is_archived'])
        
        FileVersionHistory.objects.create(
            file_version=file_version,
            action=FileVersionHistory.Action.ARCHIVED,
            performed_by=request.user,
            description='File archived by user'
        )
        
        return Response(
            {'message': 'File archived successfully'},
            status=status.HTTP_200_OK
        )
    
    @action(detail=False, methods=['get'])
    def by_object(self, request):
        """
        Get all versions for a specific object.
        
        Query params:
        - content_type: Type of object
        - object_id: ID of object
        """
        content_type = request.query_params.get('content_type')
        object_id = request.query_params.get('object_id')
        
        if not content_type or not object_id:
            return Response(
                {'error': 'content_type and object_id are required'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        versions = FileStorageService.get_all_versions(content_type, object_id)
        serializer = FileVersionListSerializer(versions, many=True)
        return Response(serializer.data)
    
    def destroy(self, request, *args, **kwargs):
        """Delete a specific version."""
        file_version = self.get_object()
        
        try:
            FileStorageService.delete_version(
                file_version.id,
                deleted_by=request.user,
                keep_file=False
            )
            
            return Response(
                {'message': 'File version deleted successfully'},
                status=status.HTTP_204_NO_CONTENT
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @staticmethod
    def _get_client_ip(request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class FileVersionHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only ViewSet for file version history/audit trail.
    
    Endpoints:
    - GET /api/file-history/ - List all history entries
    - GET /api/file-history/{id}/ - Get history entry details
    """
    
    serializer_class = FileVersionHistorySerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Get history accessible to current user."""
        return FileVersionHistory.objects.select_related(
            'file_version',
            'performed_by'
        ).order_by('-created_at')


class StorageQuotaViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing storage quota information.
    
    Endpoints:
    - GET /api/storage-quota/ - List all quotas
    - GET /api/storage-quota/{id}/ - Get quota details
    - POST /api/storage-quota/{id}/cleanup/ - Cleanup archived files
    """
    
    serializer_class = StorageQuotaSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Get quotas accessible to current user."""
        return StorageQuota.objects.all()
    
    @action(detail=True, methods=['post'])
    def cleanup(self, request, pk=None):
        """Permanently delete archived files."""
        quota = self.get_object()
        
        keep_days = request.data.get('keep_archived_days', 90)
        
        try:
            count = FileStorageService.cleanup_archived_files(keep_archived_days=keep_days)
            
            # Update quota usage
            quota.update_quota()
            
            return Response(
                {
                    'message': f'Deleted {count} archived files',
                    'files_deleted': count,
                    'new_quota_used': quota.quota_used
                },
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=True, methods=['post'])
    def auto_archive(self, request, pk=None):
        """Auto-archive old files."""
        quota = self.get_object()
        
        days = request.data.get('days', quota.auto_archive_days)
        
        try:
            count = FileStorageService.auto_archive_old_files(
                days=days,
                archived_by=request.user
            )
            
            return Response(
                {
                    'message': f'Archived {count} old files',
                    'files_archived': count
                },
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
