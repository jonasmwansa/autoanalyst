"""
core/models.py
Abstract base models shared across all tenant apps.
Every concrete model inherits from one of these.
"""

import uuid
from django.db import models
from django.conf import settings


class UUIDModel(models.Model):
    """Primary key is a UUID — never exposes sequential IDs."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimeStampedModel(UUIDModel):
    """Adds created_at / updated_at to every model."""
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]


class OwnedModel(TimeStampedModel):
    """
    Ties a record to the user who created it.
    All pipeline / connector objects are owned resources.
    """
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="%(app_label)s_%(class)s_created",
    )

    class Meta:
        abstract = True


class SoftDeleteModel(TimeStampedModel):
    """
    Soft-delete pattern — records are never hard deleted.
    Use objects.active() for non-deleted records.
    """
    deleted_at = models.DateTimeField(null=True, blank=True, db_index=True)
    is_deleted = models.BooleanField(default=False, db_index=True)

    class Meta:
        abstract = True

    def delete(self, using=None, keep_parents=False):
        from django.utils import timezone
        self.deleted_at = timezone.now()
        self.is_deleted = True
        self.save(update_fields=["deleted_at", "is_deleted"])

    def hard_delete(self):
        super().delete()


class SoftDeleteManager(models.Manager):
    def active(self):
        return self.filter(is_deleted=False)

    def deleted(self):
        return self.filter(is_deleted=True)


class BaseModel(OwnedModel, SoftDeleteModel):
    """
    The kitchen-sink base: UUID PK, timestamps, owner FK, soft delete.
    Most pipeline and connector models use this.
    """
    objects = SoftDeleteManager()

    class Meta:
        abstract = True
