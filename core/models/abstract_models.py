"""
core/models/abstract_models.py

Abstract model infrastructure every domain model in every app
(clients, accounts, and whatever follows) inherits from.

Provides:
- UUID primary keys
- created_at / updated_at timestamps
- created_by / updated_by audit fields
- audited soft deletion and restoration
- active / all-objects managers

Rules:
------
- No DRF imports here.
- No serializer or view imports here.
- No business workflow logic here.
"""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


# ============================================================
# QUERYSETS / MANAGERS
# ============================================================

class SoftDeleteQuerySet(models.QuerySet):
    """delete() soft-deletes; hard_delete() permanently removes rows."""

    def alive(self):
        return self.filter(is_deleted=False)

    def dead(self):
        return self.filter(is_deleted=True)

    def delete(self, *, user: models.Model | None = None, reason: str | None = None) -> tuple[int, dict[str, int]]:
        now = timezone.now()
        count = self.filter(is_deleted=False).update(
            is_deleted=True, deleted_at=now, deleted_by=user,
            deleted_reason=reason or "", restored_at=None, restored_by=None,
        )
        return count, {self.model._meta.label: count}

    def hard_delete(self) -> tuple[int, dict[str, int]]:
        return super().delete()

    def restore(self, *, user: models.Model | None = None) -> int:
        now = timezone.now()
        return self.filter(is_deleted=True).update(
            is_deleted=False, deleted_at=None, deleted_by=None,
            deleted_reason="", restored_at=now, restored_by=user,
        )


class ActiveManager(models.Manager.from_queryset(SoftDeleteQuerySet)):
    """Default manager — excludes soft-deleted rows."""

    def get_queryset(self):
        return super().get_queryset().alive()


class AllObjectsManager(models.Manager.from_queryset(SoftDeleteQuerySet)):
    """Unfiltered manager — includes soft-deleted rows. Admin/audit/restore only."""


# ============================================================
# UUID / TIMESTAMP / AUDIT / SOFT-DELETE MODELS
# ============================================================

class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True, db_index=True)

    class Meta:
        abstract = True
        ordering = ("-created_at",)
        get_latest_by = "created_at"


class AuditModel(models.Model):
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="%(app_label)s_%(class)s_created_records",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="%(app_label)s_%(class)s_updated_records",
    )

    class Meta:
        abstract = True


class SoftDeleteModel(models.Model):
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_reason = models.TextField(blank=True, default="")
    restored_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="%(app_label)s_%(class)s_deleted_records",
    )
    restored_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="%(app_label)s_%(class)s_restored_records",
    )

    objects = ActiveManager()
    all_objects = AllObjectsManager()

    class Meta:
        abstract = True

    def delete(self, using=None, keep_parents=False, *, user=None, reason=None, hard=False):
        if hard:
            return super().delete(using=using, keep_parents=keep_parents)
        if self.is_deleted:
            return 0, {self.__class__._meta.label: 0}

        now = timezone.now()
        self.is_deleted = True
        self.deleted_at = now
        self.deleted_by = user
        self.deleted_reason = reason or ""
        self.restored_at = None
        self.restored_by = None

        update_fields = ["is_deleted", "deleted_at", "deleted_by", "deleted_reason", "restored_at", "restored_by"]
        if hasattr(self, "updated_at"):
            self.updated_at = now
            update_fields.append("updated_at")
        self.save(update_fields=update_fields)
        return 1, {self.__class__._meta.label: 1}

    def restore(self, *, user=None, save: bool = True) -> bool:
        if not self.is_deleted:
            return False
        now = timezone.now()
        self.is_deleted = False
        self.deleted_at = None
        self.deleted_by = None
        self.deleted_reason = ""
        self.restored_at = now
        self.restored_by = user

        update_fields = ["is_deleted", "deleted_at", "deleted_by", "deleted_reason", "restored_at", "restored_by"]
        if hasattr(self, "updated_at"):
            self.updated_at = now
            update_fields.append("updated_at")
        if save:
            self.save(update_fields=update_fields)
        return True

    def hard_delete(self, using=None, keep_parents=False):
        return super().delete(using=using, keep_parents=keep_parents)


class BaseModel(UUIDModel, TimeStampedModel, AuditModel, SoftDeleteModel):
    """Master abstract base for every domain entity across every app."""

    class Meta:
        abstract = True
        ordering = ("-created_at",)
        get_latest_by = "created_at"

    def __str__(self) -> str:
        return f"{self.__class__.__name__}({self.id})"


__all__ = [
    "ActiveManager", "AllObjectsManager", "AuditModel", "BaseModel",
    "SoftDeleteModel", "SoftDeleteQuerySet", "TimeStampedModel", "UUIDModel",
]