"""
connectors/services.py
Business logic for creating connectors and fetching data from each source type.
Keeps views thin.
"""

from django.utils import timezone
import pandas as pd


class DataSourceService:

    @staticmethod
    def create_source(name, description, source_type, config, created_by, files=None):
        from .models import (
            DataSource, FileUploadConnector, DatabaseConnector,
            APIConnector, GoogleSheetsConnector,
        )
        source = DataSource.objects.create(
            name=name,
            description=description,
            source_type=source_type,
            created_by=created_by,
        )
        if source_type == DataSource.SourceType.CSV_EXCEL:
            uploaded_file = files.get("file") if files else None
            FileUploadConnector.objects.create(
                source=source,
                file=uploaded_file,
                original_filename=uploaded_file.name if uploaded_file else "",
                file_size_bytes=uploaded_file.size if uploaded_file else 0,
                mime_type=uploaded_file.content_type if uploaded_file else "",
                **{k: v for k, v in config.items() if k not in ["file", "original_filename"]},
            )
        elif source_type == DataSource.SourceType.DATABASE:
            DatabaseConnector.objects.create(source=source, **config)
        elif source_type == DataSource.SourceType.REST_API:
            APIConnector.objects.create(source=source, **config)
        elif source_type == DataSource.SourceType.GOOGLE_SHEETS:
            GoogleSheetsConnector.objects.create(source=source, **config)
        return source

    @staticmethod
    def test_connection(source):
        """Returns (success: bool, error: str)."""
        from .models import DataSource
        try:
            df = DataSourceService.fetch_data(source, max_rows=5)
            source.last_test_success = True
            source.last_test_error = ""
            source.last_tested_at = timezone.now()
            source.save(update_fields=["last_test_success", "last_test_error", "last_tested_at"])
            return True, ""
        except Exception as e:
            source.last_test_success = False
            source.last_test_error = str(e)
            source.last_tested_at = timezone.now()
            source.save(update_fields=["last_test_success", "last_test_error", "last_tested_at"])
            return False, str(e)

    @staticmethod
    def fetch_data(source, max_rows=None):
        """Fetch a DataFrame from any source type."""
        from .models import DataSource
        if source.source_type == DataSource.SourceType.CSV_EXCEL:
            return DataSourceService._fetch_file(source, max_rows)
        elif source.source_type == DataSource.SourceType.DATABASE:
            return DataSourceService._fetch_db(source, max_rows)
        elif source.source_type == DataSource.SourceType.REST_API:
            return DataSourceService._fetch_api(source, max_rows)
        elif source.source_type == DataSource.SourceType.GOOGLE_SHEETS:
            return DataSourceService._fetch_sheets(source, max_rows)
        raise ValueError(f"Unknown source type: {source.source_type}")

    @staticmethod
    def _fetch_file(source, max_rows):
        cfg = source.file_config
        path = cfg.file.path
        if path.endswith((".xlsx", ".xls")):
            df = pd.read_excel(
                path,
                sheet_name=cfg.sheet_name or 0,
                header=0 if cfg.has_header else None,
                skiprows=cfg.skip_rows or 0,
                nrows=max_rows,
            )
        else:
            df = pd.read_csv(
                path,
                delimiter=cfg.delimiter or ",",
                encoding=cfg.encoding or "utf-8",
                header=0 if cfg.has_header else None,
                skiprows=cfg.skip_rows or 0,
                nrows=max_rows,
            )
        return df

    @staticmethod
    def _fetch_db(source, max_rows):
        from sqlalchemy import create_engine, text
        cfg = source.db_config
        engine = create_engine(cfg.get_connection_string())
        query = cfg.query if cfg.query else f"SELECT * FROM {cfg.table_name}"
        if max_rows:
            query = f"SELECT * FROM ({query}) _q LIMIT {max_rows}"
        with engine.connect() as conn:
            df = pd.read_sql(text(query), conn)
        return df

    @staticmethod
    def _fetch_api(source, max_rows):
        import requests
        cfg = source.api_config
        headers = dict(cfg.headers or {})

        if cfg.auth_type == "api_key":
            headers[cfg.api_key_header] = cfg.api_key_value
        elif cfg.auth_type == "bearer":
            headers["Authorization"] = f"Bearer {cfg.bearer_token}"
        elif cfg.auth_type == "basic":
            import base64
            creds = base64.b64encode(f"{cfg.basic_username}:{cfg.basic_password}".encode()).decode()
            headers["Authorization"] = f"Basic {creds}"

        all_records = []
        params = dict(cfg.query_params or {})
        page = 1

        while True:
            if cfg.is_paginated:
                params[cfg.page_param] = page
                params[cfg.page_size_param] = cfg.page_size

            resp = requests.request(
                method=cfg.method,
                url=cfg.url,
                headers=headers,
                params=params if cfg.method == "GET" else None,
                json=cfg.body if cfg.method == "POST" else None,
                timeout=cfg.timeout_seconds,
            )
            resp.raise_for_status()
            data = resp.json()

            # Navigate to data path
            if cfg.data_path:
                for key in cfg.data_path.split("."):
                    data = data[key]

            if isinstance(data, list):
                all_records.extend(data)
            else:
                all_records.append(data)

            if not cfg.is_paginated or len(data) < cfg.page_size or page >= cfg.max_pages:
                break
            if max_rows and len(all_records) >= max_rows:
                break
            page += 1

        df = pd.DataFrame(all_records)
        return df.head(max_rows) if max_rows else df

    @staticmethod
    def _fetch_sheets(source, max_rows):
        import gspread
        import json
        from google.oauth2.service_account import Credentials

        cfg = source.sheets_config
        scopes = ["https://www.googleapis.com/auth/spreadsheets.readonly"]

        if cfg.service_account_json:
            creds_dict = json.loads(cfg.service_account_json)
        else:
            from django.conf import settings
            with open(settings.GOOGLE_SHEETS_CREDENTIALS_FILE) as f:
                creds_dict = json.load(f)

        creds = Credentials.from_service_account_info(creds_dict, scopes=scopes)
        gc = gspread.authorize(creds)
        sh = gc.open_by_key(cfg.spreadsheet_id)
        ws = sh.worksheet(cfg.sheet_name)

        if cfg.range_notation:
            records = ws.get(cfg.range_notation)
        else:
            records = ws.get_all_values()

        if cfg.has_header and records:
            headers = records[0]
            rows = records[1:]
            df = pd.DataFrame(rows, columns=headers)
        else:
            df = pd.DataFrame(records)

        return df.head(max_rows) if max_rows else df
