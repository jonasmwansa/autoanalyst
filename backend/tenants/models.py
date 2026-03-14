"""
tenants/models.py
Lives in the PUBLIC schema.
Tenant = an organisation. Domain = the subdomain that routes to it.
"""

from django.db import models
from django_tenants.models import TenantMixin, DomainMixin


class Tenant(TenantMixin):
    """
    One row per organisation. django-tenants uses this to create/route schemas.
    auto_create_schema=True means the Postgres schema is created on .save()
    """

    # ── Identity ────────────────────────────────────
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=100, unique=True)  # also the schema_name
    description = models.TextField(blank=True)
    logo = models.ImageField(upload_to="tenant_logos/", null=True, blank=True)

    # ── Subscription ────────────────────────────────
    class Plan(models.TextChoices):
        FREE = "free", "Free"
        STARTER = "starter", "Starter"
        PROFESSIONAL = "professional", "Professional"
        ENTERPRISE = "enterprise", "Enterprise"

    plan = models.CharField(max_length=20, choices=Plan.choices, default=Plan.FREE)
    plan_expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    trial_ends_at = models.DateTimeField(null=True, blank=True)

    # ── Limits (driven by plan) ──────────────────────
    max_users = models.PositiveIntegerField(default=5)
    max_datasets = models.PositiveIntegerField(default=10)
    max_pipeline_runs_per_month = models.PositiveIntegerField(default=50)
    max_upload_size_mb = models.PositiveIntegerField(default=50)

    # ── Contact ─────────────────────────────────────
    owner_email = models.EmailField()
    billing_email = models.EmailField(blank=True)

    # ── Timestamps ──────────────────────────────────
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # django-tenants required fields
    auto_create_schema = True
    auto_drop_schema = False  # Safety: never auto-drop schemas

    class Meta:
        verbose_name = "Tenant"
        verbose_name_plural = "Tenants"

    def __str__(self):
        return f"{self.name} ({self.schema_name})"

    @property
    def is_trial(self):
        from django.utils import timezone
        return self.trial_ends_at and self.trial_ends_at > timezone.now()


class Domain(DomainMixin):
    """
    Maps a domain/subdomain to a Tenant.
    e.g. acme.autoanalyst.io → Tenant(slug='acme')
    Supports multiple domains per tenant (primary + custom domain).
    """

    class Meta:
        verbose_name = "Domain"
        verbose_name_plural = "Domains"

    def __str__(self):
        return self.domain


class TenantSettings(models.Model):
    """
    Per-tenant configuration stored in the PUBLIC schema.
    Keeps non-schema config (branding, feature flags) centralized.
    """
    tenant = models.OneToOneField(
        Tenant, on_delete=models.CASCADE, related_name="settings"
    )

    # Branding
    primary_color = models.CharField(max_length=7, default="#0066cc")
    accent_color = models.CharField(max_length=7, default="#00d4ff")

    # Feature flags
    enable_db_connectors = models.BooleanField(default=False)
    enable_api_connectors = models.BooleanField(default=True)
    enable_google_sheets = models.BooleanField(default=False)
    enable_executive_summary = models.BooleanField(default=True)
    enable_scheduled_runs = models.BooleanField(default=False)

    # AI model preferences
    ai_model = models.CharField(max_length=100, default="local-deterministic")
    max_tokens_per_stage = models.PositiveIntegerField(default=1000)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Tenant Settings"

    def __str__(self):
        return f"Settings for {self.tenant.name}"
