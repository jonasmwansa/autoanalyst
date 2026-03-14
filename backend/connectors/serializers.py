"""
connectors/serializers.py
"""

from rest_framework import serializers
from .models import (
    DataSource,
    FileUploadConnector,
    DatabaseConnector,
    APIConnector,
    GoogleSheetsConnector,
)


class FileUploadConnectorSerializer(serializers.ModelSerializer):
    class Meta:
        model = FileUploadConnector
        exclude = ["source"]
        extra_kwargs = {"file": {"required": False}}


class DatabaseConnectorSerializer(serializers.ModelSerializer):
    class Meta:
        model = DatabaseConnector
        exclude = ["source"]
        extra_kwargs = {"password": {"write_only": True}}


class APIConnectorSerializer(serializers.ModelSerializer):
    class Meta:
        model = APIConnector
        exclude = ["source"]
        extra_kwargs = {
            "api_key_value": {"write_only": True},
            "bearer_token": {"write_only": True},
            "basic_password": {"write_only": True},
        }


class GoogleSheetsConnectorSerializer(serializers.ModelSerializer):
    class Meta:
        model = GoogleSheetsConnector
        exclude = ["source"]
        extra_kwargs = {
            "service_account_json": {"write_only": True},
            "oauth2_access_token": {"write_only": True},
            "oauth2_refresh_token": {"write_only": True},
        }


class DataSourceSerializer(serializers.ModelSerializer):
    """Flat serializer — returns the right nested config based on source_type."""
    file_config = FileUploadConnectorSerializer(read_only=True)
    db_config = DatabaseConnectorSerializer(read_only=True)
    api_config = APIConnectorSerializer(read_only=True)
    sheets_config = GoogleSheetsConnectorSerializer(read_only=True)
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = DataSource
        fields = [
            "id", "name", "description", "source_type", "is_active",
            "last_tested_at", "last_test_success", "last_test_error",
            "created_by_name", "created_at", "updated_at",
            "file_config", "db_config", "api_config", "sheets_config",
        ]
        read_only_fields = ["id", "last_tested_at", "last_test_success", "last_test_error", "created_at", "updated_at"]

    def get_created_by_name(self, obj):
        return obj.created_by.full_name if obj.created_by else None


class DataSourceCreateSerializer(serializers.Serializer):
    """
    Single endpoint to create a DataSource + its type-specific config.
    The 'config' block varies per source_type.
    """
    name = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True)
    source_type = serializers.ChoiceField(choices=DataSource.SourceType.choices)
    config = serializers.DictField()

    def validate(self, attrs):
        source_type = attrs["source_type"]
        config = attrs["config"]
        serializer_map = {
            DataSource.SourceType.CSV_EXCEL: FileUploadConnectorSerializer,
            DataSource.SourceType.DATABASE: DatabaseConnectorSerializer,
            DataSource.SourceType.REST_API: APIConnectorSerializer,
            DataSource.SourceType.GOOGLE_SHEETS: GoogleSheetsConnectorSerializer,
        }
        config_serializer = serializer_map[source_type](data=config)
        config_serializer.is_valid(raise_exception=True)
        attrs["config_validated"] = config_serializer.validated_data
        return attrs
