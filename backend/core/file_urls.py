"""
core/file_urls.py
URL routing for file management and versioning endpoints.
"""

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from core.file_views import FileVersionViewSet, FileVersionHistoryViewSet, StorageQuotaViewSet

router = DefaultRouter()
router.register(r'files', FileVersionViewSet, basename='file-version')
router.register(r'file-history', FileVersionHistoryViewSet, basename='file-history')
router.register(r'storage-quota', StorageQuotaViewSet, basename='storage-quota')

urlpatterns = [
    path('', include(router.urls)),
]
