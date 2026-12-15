"""core/services/audit.py — audit log writer.

Persists every audited action to ``core.AuditLog`` (append-only) and
also writes a structured log line, so the trail is both queryable and
greppable.

The row is written inside the caller's transaction: if the business
change rolls back, so does its audit row, and an action cannot commit
without its audit row.
"""
from __future__ import annotations

import json
import logging
from decimal import Decimal
from uuid import UUID

logger = logging.getLogger("core.audit")


def _json_safe(value):
    """Make ``extra`` JSON-serialisable (UUIDs, Decimals, dates...)."""
    try:
        json.dumps(value)
        return value
    except TypeError:
        pass
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(v) for v in value]
    if isinstance(value, (UUID, Decimal)):
        return str(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def record_audit_log(*, actor, action, entity, entity_id, extra=None):
    from core.models import AuditLog

    is_user = bool(actor is not None and getattr(actor, "is_authenticated", False))
    actor_id = getattr(actor, "id", None) if is_user else None
    actor_repr = str(actor) if is_user else "system"
    role = getattr(actor, "role", None) if is_user else None
    extra = _json_safe(extra or {})

    logger.info(
        "AUDIT | actor=%s | actor_id=%s | action=%s | entity=%s | entity_id=%s | extra=%s",
        actor_repr, actor_id, action, entity, entity_id, extra,
    )
    return AuditLog.objects.create(
        actor_id=actor_id,
        actor_repr=actor_repr[:255],
        actor_role=getattr(role, "name", "") or "",
        action=str(action)[:100],
        entity=str(entity)[:100],
        entity_id=str(entity_id)[:64],
        extra=extra,
    )


__all__ = ["record_audit_log"]
