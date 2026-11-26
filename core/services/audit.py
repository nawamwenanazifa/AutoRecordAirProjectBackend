"""core/services/audit.py — audit log writer.

The canonical implementation persists to a core.AuditLog model. Until
that model exists, this writes structured log lines so the audit trail
is still machine-parseable and greppable.

Deliberately does NOT import from core.middleware — this module must
work even if the middleware hasn't been written yet.
"""
from __future__ import annotations

import logging

logger = logging.getLogger("core.audit")


def record_audit_log(*, actor, action, entity, entity_id, extra=None):
    actor_id = getattr(actor, "id", None) if actor else None
    actor_repr = str(actor) if actor else "system"

    logger.info(
        "AUDIT | actor=%s | actor_id=%s | action=%s | entity=%s | entity_id=%s | extra=%s",
        actor_repr, actor_id, action, entity, entity_id, extra or {},
    )