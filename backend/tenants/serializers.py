"""
tenants/serializers.py
"""

from rest_framework import serializers
from .models import Tenant, Domain, TenantSettings


class DomainSerializer(serializers.ModelSerializer):
    class Meta:
        model = Domain
        fields = ["id", "domain", "is_primary"]


class TenantSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = TenantSettings
        exclude = ["tenant", "id"]


class TenantSerializer(serializers.ModelSerializer):
    domains = DomainSerializer(many=True, read_only=True)
    settings = TenantSettingsSerializer(read_only=True)

    class Meta:
        model = Tenant
        fields = [
            "id", "name", "slug", "description", "logo",
            "plan", "plan_expires_at", "is_active",
            "max_users", "max_datasets", "max_pipeline_runs_per_month",
            "owner_email", "billing_email",
            "created_at", "updated_at",
            "domains", "settings",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "plan_expires_at"]


class TenantRegistrationSerializer(serializers.Serializer):
    """Used during org signup to create a tenant + first admin user."""
    # Org fields
    org_name = serializers.CharField(max_length=255)
    org_slug = serializers.SlugField(max_length=100)

    # Admin user fields
    first_name = serializers.CharField(max_length=100)
    last_name = serializers.CharField(max_length=100)
    email = serializers.EmailField()
    password = serializers.CharField(min_length=8, write_only=True)

    def validate_org_slug(self, value):
        if Tenant.objects.filter(schema_name=value).exists():
            raise serializers.ValidationError("This organisation slug is already taken.")
        reserved = ["www", "api", "admin", "app", "public", "static", "media"]
        if value in reserved:
            raise serializers.ValidationError("This slug is reserved.")
        return value

    def validate_email(self, value):
        from users.models import User
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value
