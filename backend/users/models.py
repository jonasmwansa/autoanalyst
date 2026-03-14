"""
users/models.py
Custom User model with roles, profile, and tenant membership.
Lives in TENANT schema (one table per org).
"""

import uuid
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required.")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", User.Role.ADMIN)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """
    Tenant-scoped user. Email is the login identifier.
    Roles control what the user can do within their tenant.
    """

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"          # Full access, billing, settings
        ANALYST = "analyst", "Analyst"    # Create/run pipelines, manage connectors
        VIEWER = "viewer", "Viewer"       # Read-only access to results

    # ── Core fields ─────────────────────────────────
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, db_index=True)
    first_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100, blank=True)
    avatar = models.ImageField(upload_to="avatars/", null=True, blank=True)

    # ── Role & status ───────────────────────────────
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.ANALYST)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)  # Django admin access
    email_verified = models.BooleanField(default=False)

    # ── Social auth tracking ─────────────────────────
    social_provider = models.CharField(
        max_length=50, blank=True,
        help_text="google, github, or blank for email/password"
    )
    social_uid = models.CharField(max_length=255, blank=True)

    # ── Preferences ─────────────────────────────────
    timezone_pref = models.CharField(max_length=50, default="UTC")
    date_format = models.CharField(max_length=20, default="YYYY-MM-DD")
    receive_email_notifications = models.BooleanField(default=True)

    # ── Timestamps ──────────────────────────────────
    date_joined = models.DateTimeField(default=timezone.now)
    last_login = models.DateTimeField(null=True, blank=True)
    last_seen = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ["email"]

    def __str__(self):
        return f"{self.full_name} <{self.email}>"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip() or self.email

    @property
    def is_admin(self):
        return self.role == self.Role.ADMIN

    @property
    def is_analyst(self):
        return self.role in (self.Role.ADMIN, self.Role.ANALYST)


class UserInvitation(models.Model):
    """
    Invite a user to join the current tenant.
    Generates a token sent via email.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(db_index=True)
    role = models.CharField(
        max_length=20, choices=User.Role.choices, default=User.Role.ANALYST
    )
    token = models.CharField(max_length=64, unique=True)
    invited_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="sent_invitations"
    )
    accepted = models.BooleanField(default=False)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "User Invitation"

    def __str__(self):
        return f"Invite → {self.email} ({self.role})"

    @property
    def is_expired(self):
        return timezone.now() > self.expires_at
