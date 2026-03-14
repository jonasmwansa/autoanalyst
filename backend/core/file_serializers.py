"""
core/file_serializers.py
Serializers for file versioning models.
"""

from rest_framework import serializers
from core.file_models import FileVersion, FileVersionHistory, StorageQuota


class FileVersionSerializer(serializers.ModelSerializer):
    """Serializer for FileVersion model with full details."""
    
    download_url = serializers.SerializerMethodField()
    file_exists = serializers.SerializerMethodField()
    file_size_display = serializers.SerializerMethodField()
    uploaded_by_name = serializers.CharField(source='uploaded_by.get_full_name', read_only=True)
    
    class Meta:
        model = FileVersion
        fields = [
            'id',
            'original_filename',
            'file_type',
            'storage_path',
            'file_size_bytes',
            'file_size_display',
            'mime_type',
            'version_number',
            'checksum',
            'content_type',
            'object_id',
            'description',
            'uploaded_by',
            'uploaded_by_name',
            'is_active',
            'is_archived',
            'row_count',
            'column_count',
            'analysis_metadata',
            'download_url',
            'file_exists',
            'created_at',
            'updated_at'
        ]
        read_only_fields = [
            'id', 'storage_path', 'file_size_bytes', 'checksum',
            'version_number', 'created_at', 'updated_at', 'file_exists'
        ]
    
    def get_download_url(self, obj):
        """Get download URL for the file."""
        return obj.get_download_url()
    
    def get_file_exists(self, obj):
        """Check if file exists."""
        return obj.file_exists
    
    def get_file_size_display(self, obj):
        """Format file size for display."""
        size = obj.file_size_bytes
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} TB"


class FileVersionListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing file versions."""
    
    file_size_display = serializers.SerializerMethodField()
    uploaded_by_name = serializers.CharField(source='uploaded_by.get_full_name', read_only=True)
    
    class Meta:
        model = FileVersion
        fields = [
            'id',
            'original_filename',
            'file_type',
            'version_number',
            'file_size_bytes',
            'file_size_display',
            'is_active',
            'is_archived',
            'uploaded_by_name',
            'created_at'
        ]
    
    def get_file_size_display(self, obj):
        """Format file size for display."""
        size = obj.file_size_bytes
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} TB"


class FileVersionHistorySerializer(serializers.ModelSerializer):
    """Serializer for file version history/audit trail."""
    
    performed_by_name = serializers.CharField(source='performed_by.get_full_name', read_only=True)
    action_display = serializers.CharField(source='get_action_display', read_only=True)
    
    class Meta:
        model = FileVersionHistory
        fields = [
            'id',
            'file_version',
            'action',
            'action_display',
            'description',
            'performed_by',
            'performed_by_name',
            'ip_address',
            'user_agent',
            'change_details',
            'created_at'
        ]
        read_only_fields = [
            'id', 'file_version', 'action', 'performed_by',
            'ip_address', 'user_agent', 'created_at'
        ]


class StorageQuotaSerializer(serializers.ModelSerializer):
    """Serializer for storage quota information."""
    
    quota_percentage = serializers.FloatField(read_only=True)
    is_quota_exceeded = serializers.BooleanField(read_only=True)
    quota_used_display = serializers.SerializerMethodField()
    quota_limit_display = serializers.SerializerMethodField()
    
    class Meta:
        model = StorageQuota
        fields = [
            'id',
            'tenant',
            'quota_limit',
            'quota_limit_display',
            'quota_used',
            'quota_used_display',
            'quota_percentage',
            'is_quota_exceeded',
            'auto_archive_days',
            'last_cleanup_at'
        ]
        read_only_fields = ['id', 'tenant', 'quota_percentage', 'is_quota_exceeded']
    
    def get_quota_used_display(self, obj):
        """Format quota used for display."""
        size = obj.quota_used
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} TB"
    
    def get_quota_limit_display(self, obj):
        """Format quota limit for display."""
        size = obj.quota_limit
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} TB"
