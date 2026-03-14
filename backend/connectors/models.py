"""
connectors/models.py
Data source connectors: CSV/Excel uploads, DB connections, REST APIs, Google Sheets.
All live in the TENANT schema.
"""

from django.db import models
from core.models import BaseModel


class DataSource(BaseModel):
    """
    Abstract representation of a named data source.
    A pipeline's Dataset points to one of these.
    Credentials are stored encrypted (use django-fernet-fields in production).
    """

    class SourceType(models.TextChoices):
        CSV_EXCEL = "csv_excel", "CSV / Excel Upload"
        DATABASE = "database", "Database (Postgres / MySQL)"
        REST_API = "rest_api", "REST API"
        GOOGLE_SHEETS = "google_sheets", "Google Sheets"

    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    source_type = models.CharField(max_length=30, choices=SourceType.choices, db_index=True)
    is_active = models.BooleanField(default=True)

    # Last connection test result
    last_tested_at = models.DateTimeField(null=True, blank=True)
    last_test_success = models.BooleanField(null=True, blank=True)
    last_test_error = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Data Source"

    def __str__(self):
        return f"{self.name} ({self.source_type})"


class FileUploadConnector(models.Model):
    """
    Stores an uploaded CSV or Excel file.
    One-to-one with DataSource(source_type=csv_excel).
    """
    source = models.OneToOneField(
        DataSource, on_delete=models.CASCADE, related_name="file_config"
    )
    file = models.FileField(upload_to="uploads/datasets/")
    original_filename = models.CharField(max_length=255)
    file_size_bytes = models.BigIntegerField(default=0)
    mime_type = models.CharField(max_length=100, blank=True)

    # Sheet selection for Excel
    sheet_name = models.CharField(max_length=255, blank=True, default="Sheet1")

    # Parsing options
    has_header = models.BooleanField(default=True)
    delimiter = models.CharField(max_length=5, default=",")
    encoding = models.CharField(max_length=20, default="utf-8")
    skip_rows = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "File Upload Connector"

    def __str__(self):
        return f"File: {self.original_filename}"


class DatabaseConnector(models.Model):
    """
    Connection config for Postgres or MySQL.
    Password should be encrypted at rest in production.
    """

    class Engine(models.TextChoices):
        POSTGRESQL = "postgresql", "PostgreSQL"
        MYSQL = "mysql", "MySQL"

    source = models.OneToOneField(
        DataSource, on_delete=models.CASCADE, related_name="db_config"
    )
    engine = models.CharField(max_length=20, choices=Engine.choices, default=Engine.POSTGRESQL)
    host = models.CharField(max_length=255)
    port = models.PositiveIntegerField(default=5432)
    database = models.CharField(max_length=255)
    username = models.CharField(max_length=255)
    password = models.CharField(max_length=512)  # TODO: encrypt with Fernet
    ssl_mode = models.CharField(
        max_length=20,
        choices=[("disable", "Disable"), ("require", "Require"), ("verify-ca", "Verify CA")],
        default="require",
    )
    ssl_ca_cert = models.TextField(blank=True)

    # Query config
    query = models.TextField(
        blank=True,
        help_text="Optional SQL SELECT to use instead of full table."
    )
    table_name = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = "Database Connector"

    def get_connection_string(self):
        engine_prefix = "postgresql" if self.engine == self.Engine.POSTGRESQL else "mysql+pymysql"
        return f"{engine_prefix}://{self.username}:{self.password}@{self.host}:{self.port}/{self.database}"

    def __str__(self):
        return f"{self.engine}://{self.host}/{self.database}"


class APIConnector(models.Model):
    """
    REST API data source.
    Fetches JSON data from a paginated or single-response endpoint.
    """

    class AuthType(models.TextChoices):
        NONE = "none", "No Auth"
        API_KEY = "api_key", "API Key"
        BEARER = "bearer", "Bearer Token"
        BASIC = "basic", "Basic Auth"
        OAUTH2 = "oauth2", "OAuth2"

    class HttpMethod(models.TextChoices):
        GET = "GET", "GET"
        POST = "POST", "POST"

    source = models.OneToOneField(
        DataSource, on_delete=models.CASCADE, related_name="api_config"
    )
    url = models.URLField(max_length=2000)
    method = models.CharField(max_length=10, choices=HttpMethod.choices, default=HttpMethod.GET)

    # Auth
    auth_type = models.CharField(max_length=20, choices=AuthType.choices, default=AuthType.NONE)
    api_key_header = models.CharField(max_length=100, blank=True, default="X-API-Key")
    api_key_value = models.CharField(max_length=512, blank=True)
    bearer_token = models.CharField(max_length=2048, blank=True)
    basic_username = models.CharField(max_length=255, blank=True)
    basic_password = models.CharField(max_length=512, blank=True)

    # Request config
    headers = models.JSONField(default=dict, blank=True)
    query_params = models.JSONField(default=dict, blank=True)
    body = models.JSONField(default=dict, blank=True)
    timeout_seconds = models.PositiveIntegerField(default=30)

    # Response parsing
    data_path = models.CharField(
        max_length=500, blank=True,
        help_text="Dot-notation path to the array in response. e.g. 'data.results'"
    )

    # Pagination
    is_paginated = models.BooleanField(default=False)
    pagination_type = models.CharField(
        max_length=20,
        choices=[("page", "Page-based"), ("cursor", "Cursor-based"), ("offset", "Offset-based")],
        blank=True,
    )
    page_param = models.CharField(max_length=50, default="page", blank=True)
    page_size_param = models.CharField(max_length=50, default="page_size", blank=True)
    page_size = models.PositiveIntegerField(default=100)
    max_pages = models.PositiveIntegerField(default=10)

    class Meta:
        verbose_name = "API Connector"

    def __str__(self):
        return f"API: {self.url}"


class GoogleSheetsConnector(models.Model):
    """
    Google Sheets connector.
    Uses a service account or OAuth2 user token.
    """

    class AuthMethod(models.TextChoices):
        SERVICE_ACCOUNT = "service_account", "Service Account (recommended)"
        OAUTH2 = "oauth2", "User OAuth2"

    source = models.OneToOneField(
        DataSource, on_delete=models.CASCADE, related_name="sheets_config"
    )
    spreadsheet_id = models.CharField(
        max_length=255, help_text="The ID from the Google Sheets URL."
    )
    sheet_name = models.CharField(max_length=255, default="Sheet1")
    range_notation = models.CharField(
        max_length=50, blank=True,
        help_text="Optional A1 notation range, e.g. A1:Z100. Leave blank for entire sheet."
    )
    auth_method = models.CharField(
        max_length=20, choices=AuthMethod.choices, default=AuthMethod.SERVICE_ACCOUNT
    )
    # Service account JSON (stored encrypted in production)
    service_account_json = models.TextField(
        blank=True,
        help_text="Service account credentials JSON. Leave blank to use server default."
    )
    # OAuth2 tokens
    oauth2_access_token = models.TextField(blank=True)
    oauth2_refresh_token = models.TextField(blank=True)
    oauth2_token_expiry = models.DateTimeField(null=True, blank=True)

    has_header = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Google Sheets Connector"

    def __str__(self):
        return f"Sheets: {self.spreadsheet_id}/{self.sheet_name}"
