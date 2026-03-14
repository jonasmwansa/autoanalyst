"""
AutoAnalyst Root URLs
Public schema: tenant management, auth
Tenant schemas: all feature APIs
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)

# ──────────────────────────────────────────────
# Public schema URLs (accessible to all tenants)
# Served at: api.autoanalyst.io or localhost:8000
# ──────────────────────────────────────────────
public_urlpatterns = [
    path("admin/", admin.site.urls),

    # Tenant / org management
    path("api/v1/tenants/", include("tenants.urls", namespace="tenants")),

    # Auth (JWT + social) — lives in public schema
    path("api/v1/auth/", include("users.auth_urls", namespace="auth")),

    # Social auth via allauth
    path("accounts/", include("allauth.urls")),

    # API schema / docs
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]

# ──────────────────────────────────────────────
# Tenant-scoped URLs
# Served at: {tenant}.autoanalyst.io
# ──────────────────────────────────────────────
tenant_urlpatterns = [
    # Users & profile management
    path("api/v1/users/", include("users.urls", namespace="users")),

    # Data source connectors (CSV, DB, API, Google Sheets)
    path("api/v1/connectors/", include("connectors.urls", namespace="connectors")),

    # Pipeline: datasets, runs, stages, findings, summaries
    path("api/v1/pipeline/", include("pipeline.urls", namespace="pipeline")),
]

# django-tenants expects urlpatterns
urlpatterns = public_urlpatterns + tenant_urlpatterns

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
