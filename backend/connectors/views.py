"""
connectors/views.py
"""

from rest_framework import generics, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from core.mixins import TenantQuerySetMixin, CreatedByMixin, SoftDeleteMixin
from users.permissions import IsAnalystOrAbove, IsOwnerOrAdmin
from .models import DataSource
from .serializers import DataSourceSerializer, DataSourceCreateSerializer
from .services import DataSourceService


class DataSourceViewSet(TenantQuerySetMixin, CreatedByMixin, SoftDeleteMixin, ModelViewSet):
    """
    /api/v1/connectors/                   GET list, POST create
    /api/v1/connectors/<id>/              GET, PATCH, DELETE
    /api/v1/connectors/<id>/test/         POST — test connection
    /api/v1/connectors/<id>/preview/      GET — fetch sample rows
    """
    queryset = DataSource.objects.all().select_related(
        "file_config", "db_config", "api_config", "sheets_config", "created_by"
    )
    permission_classes = [permissions.IsAuthenticated, IsAnalystOrAbove]
    lookup_field = "id"
    filterset_fields = ["source_type", "is_active"]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at"]

    def get_serializer_class(self):
        if self.action == "create":
            return DataSourceCreateSerializer
        return DataSourceSerializer

    def create(self, request, *args, **kwargs):
        serializer = DataSourceCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        source = DataSourceService.create_source(
            name=data["name"],
            description=data.get("description", ""),
            source_type=data["source_type"],
            config=data["config_validated"],
            created_by=request.user,
            files=request.FILES,
        )
        return Response(
            DataSourceSerializer(source).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def test(self, request, id=None):
        """POST /api/v1/connectors/<id>/test/"""
        source = self.get_object()
        success, error = DataSourceService.test_connection(source)
        return Response({
            "success": success,
            "error": error,
            "tested_at": source.last_tested_at,
        })

    @action(detail=True, methods=["get"])
    def preview(self, request, id=None):
        """GET /api/v1/connectors/<id>/preview/?rows=20"""
        source = self.get_object()
        rows = int(request.query_params.get("rows", 20))
        try:
            df = DataSourceService.fetch_data(source, max_rows=rows)
            return Response({
                "columns": list(df.columns),
                "rows": df.to_dict(orient="records"),
                "total_rows": len(df),
            })
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
