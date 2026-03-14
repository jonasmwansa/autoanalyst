"""
users/views.py
Tenant-scoped user management.
"""

import secrets
from datetime import timedelta

from django.utils import timezone
from rest_framework import generics, status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from core.mixins import TenantQuerySetMixin, SoftDeleteMixin
from .models import User, UserInvitation
from .serializers import (
    UserSerializer,
    UserUpdateSerializer,
    ChangePasswordSerializer,
    UserInvitationSerializer,
    InviteUserSerializer,
    CustomTokenObtainPairSerializer,
)
from .permissions import IsAdmin, IsAnalystOrAbove, IsOwnerOrAdmin


# ── Auth ─────────────────────────────────────────────────────────────────────

class CustomTokenObtainPairView(TokenObtainPairView):
    """POST /api/v1/auth/login/  — returns JWT with user data + role."""
    serializer_class = CustomTokenObtainPairSerializer


class MeView(generics.RetrieveUpdateAPIView):
    """
    GET  /api/v1/users/me/   — current user profile
    PATCH /api/v1/users/me/  — update profile fields
    """
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return UserUpdateSerializer
        return UserSerializer


class ChangePasswordView(APIView):
    """POST /api/v1/users/me/change-password/"""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user

        if not user.check_password(serializer.validated_data["old_password"]):
            return Response(
                {"old_password": "Incorrect password."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        return Response({"status": "success", "message": "Password updated."})


# ── Team management ──────────────────────────────────────────────────────────

class UserListView(TenantQuerySetMixin, generics.ListAPIView):
    """
    GET /api/v1/users/  — list all users in this tenant (admin only)
    """
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdmin]
    queryset = User.objects.all()
    search_fields = ["email", "first_name", "last_name"]
    ordering_fields = ["date_joined", "email", "role"]


class UserDetailView(TenantQuerySetMixin, generics.RetrieveUpdateDestroyAPIView):
    """
    GET/PATCH/DELETE /api/v1/users/<id>/
    Admins can change roles; owners can update their own profile.
    """
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]
    queryset = User.objects.all()
    lookup_field = "id"

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return UserUpdateSerializer
        return UserSerializer

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance == request.user:
            return Response(
                {"detail": "You cannot delete your own account."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        return Response({"status": "success", "message": "User deactivated."})


# ── Invitations ───────────────────────────────────────────────────────────────

class InviteUserView(APIView):
    """
    POST /api/v1/users/invite/
    Creates an invitation token and (TODO) sends an email.
    """
    permission_classes = [permissions.IsAuthenticated, IsAdmin]

    def post(self, request):
        serializer = InviteUserSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Check if user already exists in this tenant
        if User.objects.filter(email=data["email"]).exists():
            return Response(
                {"email": "A user with this email already exists in your organisation."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        invitation, created = UserInvitation.objects.update_or_create(
            email=data["email"],
            accepted=False,
            defaults={
                "role": data["role"],
                "token": secrets.token_urlsafe(32),
                "invited_by": request.user,
                "expires_at": timezone.now() + timedelta(days=7),
            },
        )

        # TODO: send invitation email via Celery task
        # send_invitation_email.delay(invitation.id)

        return Response(
            UserInvitationSerializer(invitation).data,
            status=status.HTTP_201_CREATED,
        )


class AcceptInvitationView(APIView):
    """
    POST /api/v1/users/accept-invitation/
    Public endpoint — validates token and creates the user.
    """
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        from .serializers import UserCreateSerializer
        token = request.data.get("token")
        try:
            invitation = UserInvitation.objects.get(token=token, accepted=False)
        except UserInvitation.DoesNotExist:
            return Response(
                {"token": "Invalid or already-used invitation token."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if invitation.is_expired:
            return Response(
                {"token": "This invitation has expired."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = UserCreateSerializer(data={**request.data, "email": invitation.email})
        serializer.is_valid(raise_exception=True)
        user = serializer.save(role=invitation.role)

        invitation.accepted = True
        invitation.save(update_fields=["accepted"])

        return Response(
            {"status": "success", "message": "Account created.", "user": UserSerializer(user).data},
            status=status.HTTP_201_CREATED,
        )


class InvitationListView(TenantQuerySetMixin, generics.ListAPIView):
    """GET /api/v1/users/invitations/"""
    serializer_class = UserInvitationSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdmin]
    queryset = UserInvitation.objects.filter(accepted=False)
