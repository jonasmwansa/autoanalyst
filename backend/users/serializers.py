"""
users/serializers.py
"""

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.contrib.auth.password_validation import validate_password
from .models import User, UserInvitation
from core.notification_models import (
    PushSubscription, NotificationPreference, NotificationLog
)


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.ReadOnlyField()

    class Meta:
        model = User
        fields = [
            "id", "email", "first_name", "last_name", "full_name",
            "avatar", "role", "is_active", "email_verified",
            "social_provider", "timezone", "date_format",
            "receive_email_notifications", "date_joined", "last_seen",
        ]
        read_only_fields = [
            "id", "email", "email_verified", "social_provider",
            "date_joined", "last_seen",
        ]


class UserCreateSerializer(serializers.ModelSerializer):
    """Used when an invited user sets up their account."""
    password = serializers.CharField(write_only=True, validators=[validate_password])
    password_confirm = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = [
            "email", "first_name", "last_name",
            "password", "password_confirm", "timezone",
        ]

    def validate(self, attrs):
        if attrs["password"] != attrs.pop("password_confirm"):
            raise serializers.ValidationError({"password": "Passwords do not match."})
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class UserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "first_name", "last_name", "avatar",
            "timezone", "date_format", "receive_email_notifications",
        ]


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, validators=[validate_password])
    new_password_confirm = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError({"new_password": "Passwords do not match."})
        return attrs


class UserInvitationSerializer(serializers.ModelSerializer):
    invited_by_name = serializers.SerializerMethodField()

    class Meta:
        model = UserInvitation
        fields = [
            "id", "email", "role", "token", "invited_by_name",
            "accepted", "expires_at", "created_at",
        ]
        read_only_fields = ["id", "token", "accepted", "created_at"]

    def get_invited_by_name(self, obj):
        return obj.invited_by.full_name if obj.invited_by else None


class InviteUserSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=User.Role.choices, default=User.Role.ANALYST)


# ── JWT custom claims ────────────────────────────────────────────────────────

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Adds user info and tenant slug to JWT claims."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["email"] = user.email
        token["full_name"] = user.full_name
        token["role"] = user.role
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


# ── Notification Serializers ────────────────────────────────────────────────

class PushSubscriptionSerializer(serializers.ModelSerializer):
    """Serializer for web push notification subscriptions."""
    
    class Meta:
        model = PushSubscription
        fields = [
            "id", "endpoint", "p256dh", "auth",
            "device_type", "is_active", "last_used", "created_at"
        ]
        read_only_fields = ["id", "created_at", "last_used"]


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    """Serializer for user notification preferences."""
    
    class Meta:
        model = NotificationPreference
        fields = [
            "pipeline_started_channel",
            "pipeline_completed_channel",
            "pipeline_failed_channel",
            "analysis_ready_channel",
            "team_invite_channel",
            "system_alert_channel",
            "report_generated_channel",
            "quiet_hours_enabled",
            "quiet_hours_start",
            "quiet_hours_end",
            "digest_frequency",
        ]


class NotificationLogSerializer(serializers.ModelSerializer):
    """Serializer for notification history/logs."""
    
    class Meta:
        model = NotificationLog
        fields = [
            "id", "notification_type", "channel", "status",
            "recipient", "subject", "message", "response_code",
            "error_message", "context_data", "created_at", "sent_at"
        ]
        read_only_fields = [
            "id", "created_at", "sent_at", "response_code", "error_message"
        ]
