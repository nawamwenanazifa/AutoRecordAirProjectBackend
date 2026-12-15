"""
core/models/audit_log_model.py
==============================
The system-wide, append-only audit trail (spec §6 "Activity audit logs",
Requisition §8 "Immutable audit log", §11 "Audit readiness").

Every service writes here through ``core.services.audit.record_audit_log``.
Rows can be created but never changed or deleted through the ORM: an
attempt raises ``AuditLogImmutable``. (A database administrator can
still alter the table directly; protect that at the database level
with a role that has INSERT/SELECT only on this table.)
"""
import uuid

from django.conf import settings
from django.db import models


class AuditLogImmutable(Exception):
    """Raised when code tries to change or delete an audit row."""


class AuditLogQuerySet(models.QuerySet):
    def update(self, **kwargs):  # noqa: D401
        raise AuditLogImmutable("Audit log rows cannot be updated.")

    def delete(self):
        raise AuditLogImmutable("Audit log rows cannot be deleted.")


class AuditLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    # Kept as text so the trail still reads correctly if the user is
    # later renamed or removed.
    actor_repr = models.CharField(max_length=255, blank=True, default="system")
    actor_role = models.CharField(max_length=64, blank=True, default="")
    action = models.CharField(max_length=100, db_index=True)
    entity = models.CharField(max_length=100, db_index=True)
    entity_id = models.CharField(max_length=64, db_index=True)
    extra = models.JSONField(default=dict, blank=True)

    objects = AuditLogQuerySet.as_manager()

    class Meta:
        app_label = "core"
        db_table = "core_audit_log"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["entity", "entity_id"])]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise AuditLogImmutable("Audit log rows cannot be updated.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AuditLogImmutable("Audit log rows cannot be deleted.")

    def __str__(self):
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.actor_repr} {self.action} {self.entity}:{self.entity_id}"
