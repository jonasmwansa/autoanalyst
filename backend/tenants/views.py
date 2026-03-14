"""
tenants/views.py
"""

from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from django_tenants.utils import schema_context
from django.db import transaction

from .models import Tenant, Domain, TenantSettings
from .serializers import (
    TenantSerializer,
    TenantSettingsSerializer,
    TenantRegistrationSerializer,
)


class TenantRegistrationView(APIView):
    """
    POST /api/v1/tenants/register/
    Creates a new tenant schema, domain, and first admin user atomically.
    Public endpoint — no auth required.
    """
    permission_classes = [permissions.AllowAny]

    @transaction.atomic
    def post(self, request):
        serializer = TenantRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # 1. Create the Tenant (this triggers Postgres schema creation)
        tenant = Tenant.objects.create(
            name=data["org_name"],
            slug=data["org_slug"],
            schema_name=data["org_slug"],
            owner_email=data["email"],
        )

        # 2. Create primary domain
        Domain.objects.create(
            tenant=tenant,
            domain=f"{data['org_slug']}.autoanalyst.io",
            is_primary=True,
        )

        # 3. Create default settings
        TenantSettings.objects.create(tenant=tenant)

        # 4. Create the admin user inside the new schema
        with schema_context(tenant.schema_name):
            from users.models import User
            user = User.objects.create_superuser(
                email=data["email"],
                password=data["password"],
                first_name=data["first_name"],
                last_name=data["last_name"],
                role=User.Role.ADMIN,
            )

        return Response(
            {
                "status": "success",
                "message": f"Organisation '{tenant.name}' created.",
                "tenant": TenantSerializer(tenant).data,
                "subdomain": f"{tenant.slug}.autoanalyst.io",
            },
            status=status.HTTP_201_CREATED,
        )


class TenantDetailView(generics.RetrieveUpdateAPIView):
    """
    GET/PATCH /api/v1/tenants/me/
    Returns the current tenant's details. Admin only.
    """
    serializer_class = TenantSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        from django_tenants.utils import get_tenant
        return get_tenant(self.request)


class TenantSettingsView(generics.RetrieveUpdateAPIView):
    """
    GET/PATCH /api/v1/tenants/settings/
    """
    serializer_class = TenantSettingsSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        from django_tenants.utils import get_tenant
        tenant = get_tenant(self.request)
        settings_obj, _ = TenantSettings.objects.get_or_create(tenant=tenant)
        return settings_obj
