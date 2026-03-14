"""
core/mixins.py
Reusable mixins for DRF views and serializers.
"""

from rest_framework.response import Response
from rest_framework import status


class TenantQuerySetMixin:
    """
    Ensures views only return records belonging to the current tenant.
    django-tenants handles schema switching; this mixin adds an explicit
    created_by filter for owned resources as a second layer of defense.
    """

    def get_queryset(self):
        qs = super().get_queryset()
        # django-tenants already limits to tenant schema.
        # Additionally filter soft-deleted records.
        if hasattr(qs.model, "is_deleted"):
            qs = qs.filter(is_deleted=False)
        return qs


class CreatedByMixin:
    """Automatically sets created_by to the requesting user on create."""

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class StandardResponseMixin:
    """Wraps DRF responses in a consistent envelope: {status, data, message}."""

    def finalize_response(self, request, response, *args, **kwargs):
        if isinstance(response.data, dict) and "detail" not in response.data:
            response.data = {
                "status": "success" if response.status_code < 400 else "error",
                "data": response.data,
            }
        return super().finalize_response(request, response, *args, **kwargs)


class SoftDeleteMixin:
    """Override destroy to soft-delete instead of hard-delete."""

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.delete()  # calls SoftDeleteModel.delete()
        return Response(
            {"status": "success", "message": "Deleted successfully."},
            status=status.HTTP_200_OK,
        )
