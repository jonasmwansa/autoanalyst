"""
users/permissions.py
Role-based permission classes for DRF views.
"""

from rest_framework.permissions import BasePermission


class IsAdmin(BasePermission):
    """Only tenant admins."""
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_admin)


class IsAnalystOrAbove(BasePermission):
    """Admins and analysts can create/modify resources."""
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_analyst)


class IsOwnerOrAdmin(BasePermission):
    """Object-level: owner or admin can modify."""
    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated:
            return False
        if request.user.is_admin:
            return True
        created_by = getattr(obj, "created_by", None)
        return created_by == request.user
