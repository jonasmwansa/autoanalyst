"""
core/file_admin.py
Django admin configuration for file versioning models.

Register these in core/admin.py or create a separate file and import.
"""

from django.contrib import admin
from django.utils.html import format_html
from core.file_models import FileVersion, FileVersionHistory, StorageQuota


@admin.register(FileVersion)
class FileVersionAdmin(admin.ModelAdmin):
    """Admin interface for FileVersion model."""
    
    list_display = (
        'filename_display',
        'version_number',
        'content_type',
        'file_size_display',
        'checksum_short',
        'status_display',
        'uploaded_by_display',
        'created_at'
    )
    
    list_filter = (
        'content_type',
        'file_type',
        'is_active',
        'is_archived',
        'created_at'
    )
    
    search_fields = (
        'original_filename',
        'object_id',
        'checksum'
    )
    
    readonly_fields = (
        'storage_path',
        'file_size_bytes',
        'checksum',
        'version_number',
        'created_at',
        'updated_at',
        'file_exists_display',
        'full_path_display',
        'download_button'
    )
    
    fieldsets = (
        ('File Information', {
            'fields': (
                'original_filename',
                'file_type',
                'mime_type'
            )
        }),
        ('Storage', {
            'fields': (
                'storage_path',
                'full_path_display',
                'file_size_bytes',
                'file_exists_display',
                'download_button'
            )
        }),
        ('Versioning', {
            'fields': (
                'version_number',
                'checksum'
            )
        }),
        ('Association', {
            'fields': (
                'content_type',
                'object_id',
                'description'
            )
        }),
        ('Metadata', {
            'fields': (
                'row_count',
                'column_count',
                'analysis_metadata'
            ),
            'classes': ('collapse',)
        }),
        ('Status', {
            'fields': (
                'is_active',
                'is_archived'
            )
        }),
        ('Ownership', {
            'fields': (
                'uploaded_by',
                'created_at',
                'updated_at'
            )
        })
    )
    
    def filename_display(self, obj):
        """Display filename with truncation."""
        return obj.original_filename[:50] + ('...' if len(obj.original_filename) > 50 else '')
    filename_display.short_description = 'Filename'
    
    def file_size_display(self, obj):
        """Display file size in human-readable format."""
        size = obj.file_size_bytes
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} TB"
    file_size_display.short_description = 'Size'
    
    def checksum_short(self, obj):
        """Display shortened checksum."""
        if obj.checksum:
            return obj.checksum[:16] + '...'
        return '-'
    checksum_short.short_description = 'Checksum'
    
    def status_display(self, obj):
        """Display status with color coding."""
        if obj.is_archived:
            color = '#FFA500'  # Orange
            status = 'ARCHIVED'
        elif obj.is_active:
            color = '#28a745'  # Green
            status = 'ACTIVE'
        else:
            color = '#6c757d'  # Gray
            status = 'INACTIVE'
        
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; '
            'border-radius: 3px;">{}</span>',
            color,
            status
        )
    status_display.short_description = 'Status'
    
    def uploaded_by_display(self, obj):
        """Display user of who uploaded."""
        if obj.uploaded_by:
            return f"{obj.uploaded_by.get_full_name() or obj.uploaded_by.username}"
        return '-'
    uploaded_by_display.short_description = 'Uploaded By'
    
    def file_exists_display(self, obj):
        """Display if file exists on disk."""
        if obj.file_exists:
            return format_html(
                '<span style="color: #28a745;"><strong>✓</strong> File exists</span>'
            )
        else:
            return format_html(
                '<span style="color: #dc3545;"><strong>✗</strong> File missing</span>'
            )
    file_exists_display.short_description = 'File Status'
    
    def full_path_display(self, obj):
        """Display full file path."""
        return format_html(
            '<code style="background-color: #f5f5f5; padding: 5px; '
            'display: block; overflow-x: auto; word-break: break-all;">{}</code>',
            str(obj.full_path)
        )
    full_path_display.short_description = 'Full Path'
    
    def download_button(self, obj):
        """Display download button."""
        if obj.file_exists:
            return format_html(
                '<a class="button" href="{}">'
                'Download File</a>',
                obj.get_download_url()
            )
        return '-'
    download_button.short_description = 'Actions'


@admin.register(FileVersionHistory)
class FileVersionHistoryAdmin(admin.ModelAdmin):
    """Admin interface for FileVersionHistory model (audit trail)."""
    
    list_display = (
        'file_version_display',
        'action_display',
        'performed_by_display',
        'created_at'
    )
    
    list_filter = (
        'action',
        'created_at',
        'file_version__content_type'
    )
    
    search_fields = (
        'file_version__original_filename',
        'performed_by__username',
        'ip_address'
    )
    
    readonly_fields = (
        'file_version',
        'action',
        'description',
        'performed_by',
        'ip_address',
        'user_agent',
        'change_details',
        'created_at'
    )
    
    fieldsets = (
        ('Operation', {
            'fields': (
                'file_version',
                'action',
                'description'
            )
        }),
        ('Performed By', {
            'fields': (
                'performed_by',
                'ip_address',
                'user_agent'
            )
        }),
        ('Changes', {
            'fields': (
                'change_details',
            ),
            'classes': ('collapse',)
        }),
        ('Timestamp', {
            'fields': (
                'created_at',
            )
        })
    )
    
    def file_version_display(self, obj):
        """Display filename and version."""
        return f"{obj.file_version.original_filename} (v{obj.file_version.version_number})"
    file_version_display.short_description = 'File'
    
    def action_display(self, obj):
        """Display action with color coding."""
        actions_colors = {
            'created': '#28a745',
            'updated': '#17a2b8',
            'restored': '#007bff',
            'deleted': '#dc3545',
            'archived': '#ffc107',
            'downloaded': '#6c757d'
        }
        
        color = actions_colors.get(obj.action, '#6c757d')
        
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; '
            'border-radius: 3px;">{}</span>',
            color,
            obj.get_action_display()
        )
    action_display.short_description = 'Action'
    
    def performed_by_display(self, obj):
        """Display user who performed action."""
        if obj.performed_by:
            return obj.performed_by.get_full_name() or obj.performed_by.username
        return 'System'
    performed_by_display.short_description = 'Performed By'


@admin.register(StorageQuota)
class StorageQuotaAdmin(admin.ModelAdmin):
    """Admin interface for StorageQuota model."""
    
    list_display = (
        'tenant_display',
        'quota_used_bar',
        'quota_percentage',
        'auto_archive_days',
        'last_cleanup_at'
    )
    
    list_filter = (
        'created_at',
        'last_cleanup_at'
    )
    
    readonly_fields = (
        'quota_used',
        'quota_percentage',
        'is_quota_exceeded',
        'quota_used_display',
        'quota_limit_display',
        'created_at',
        'updated_at'
    )
    
    fieldsets = (
        ('Tenant', {
            'fields': (
                'tenant',
            )
        }),
        ('Quota Usage', {
            'fields': (
                'quota_limit',
                'quota_limit_display',
                'quota_used',
                'quota_used_display',
                'quota_percentage',
                'is_quota_exceeded'
            )
        }),
        ('Automatic Maintenance', {
            'fields': (
                'auto_archive_days',
                'last_cleanup_at'
            )
        }),
        ('Timestamps', {
            'fields': (
                'created_at',
                'updated_at'
            )
        })
    )
    
    actions = ['update_quotas', 'auto_archive_files', 'cleanup_archived']
    
    def tenant_display(self, obj):
        """Display tenant name."""
        return obj.tenant.name if obj.tenant else 'Default'
    tenant_display.short_description = 'Tenant'
    
    def quota_used_bar(self, obj):
        """Display quota usage as a progress bar."""
        percentage = obj.quota_percentage
        
        if percentage < 50:
            color = '#28a745'  # Green
        elif percentage < 80:
            color = '#ffc107'  # Yellow
        else:
            color = '#dc3545'  # Red
        
        return format_html(
            '<div style="background-color: #e9ecef; border-radius: 5px; '
            'overflow: hidden; width: 200px; height: 20px;">'
            '<div style="background-color: {}; width: {}%; height: 100%; '
            'display: flex; align-items: center; justify-content: center; '
            'color: white; font-size: 12px; font-weight: bold;">'
            '{}%'
            '</div></div>',
            color,
            min(percentage, 100),
            round(percentage, 1)
        )
    quota_used_bar.short_description = 'Usage'
    
    def quota_used_display(self, obj):
        """Display quota used in human-readable format."""
        size = obj.quota_used
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} TB"
    quota_used_display.short_description = 'Used'
    
    def quota_limit_display(self, obj):
        """Display quota limit in human-readable format."""
        size = obj.quota_limit
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} TB"
    quota_limit_display.short_description = 'Limit'
    
    def update_quotas(self, request, queryset):
        """Admin action: Update quota usage."""
        for quota in queryset:
            quota.update_quota()
        self.message_user(request, f"Updated {queryset.count()} quotas")
    update_quotas.short_description = "Update quota usage"
    
    def auto_archive_files(self, request, queryset):
        """Admin action: Auto-archive old files."""
        from core.file_services import FileStorageService
        
        total_archived = 0
        for quota in queryset:
            count = FileStorageService.auto_archive_old_files(
                days=quota.auto_archive_days,
                archived_by=request.user
            )
            total_archived += count
        
        self.message_user(request, f"Archived {total_archived} files")
    auto_archive_files.short_description = "Auto-archive old files"
    
    def cleanup_archived(self, request, queryset):
        """Admin action: Cleanup archived files."""
        from core.file_services import FileStorageService
        
        total_deleted = 0
        for quota in queryset:
            count = FileStorageService.cleanup_archived_files(
                keep_archived_days=90
            )
            total_deleted += count
        
        self.message_user(request, f"Deleted {total_deleted} archived files")
    cleanup_archived.short_description = "Cleanup archived files (>90 days)"
