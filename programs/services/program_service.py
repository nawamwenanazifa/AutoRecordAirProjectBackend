"""
programs/services/program_service.py
====================================

Approval workflow for Program (§2.B).

Only the Programs Director or Director may approve or reject a program.
The view layer gates the caller's role; this service enforces the
business rules:

- A program can be approved only from PENDING or REJECTED.
- A program can be rejected only from PENDING or APPROVED.
- Rejection requires a reason.
- Every transition writes an audit row (§6).
"""
from __future__ import annotations

from django.utils import timezone

from core.constants.choices import ApprovalStatus
from core.exceptions import BusinessRuleViolation
from core.services.audit import record_audit_log
from programs.exceptions import (
    ProgramAlreadyInTargetStatus,
    ProgramNotFound,
)
from programs.models import Program


# =============================================================================
# INTERNAL HELPERS
# =============================================================================

def _get_program(program_id):
    program = Program.objects.filter(pk=program_id).first()
    if program is None:
        raise ProgramNotFound()
    return program


# =============================================================================
# PUBLIC OPERATIONS
# =============================================================================

def approve_program(*, program_id, actor, comment=""):
    """Mark a program as approved by the Programs Director.

    Raises:
        ProgramNotFound
        ProgramAlreadyInTargetStatus — if already APPROVED.
    """
    program = _get_program(program_id)

    if program.approval_status == ApprovalStatus.APPROVED:
        raise ProgramAlreadyInTargetStatus(
            message="This program is already approved."
        )

    program.approval_status = ApprovalStatus.APPROVED
    program.approved_by = actor
    program.approved_at = timezone.now()
    program.rejection_reason = ""
    program.updated_by = actor
    program.save(update_fields=[
        "approval_status", "approved_by", "approved_at",
        "rejection_reason", "updated_by", "updated_at",
    ])

    record_audit_log(
        actor=actor,
        action="program.approved",
        entity="programs.Program",
        entity_id=program.pk,
        extra={"comment": comment},
    )
    return program


def reject_program(*, program_id, actor, reason):
    """Mark a program as rejected. A reason is mandatory.

    Raises:
        ProgramNotFound
        ProgramAlreadyInTargetStatus — if already REJECTED.
        BusinessRuleViolation — if reason is empty.
    """
    if not reason or not reason.strip():
        raise BusinessRuleViolation(
            message="A rejection reason is required.",
            code="PROGRAM_REJECTION_REASON_REQUIRED",
        )

    program = _get_program(program_id)

    if program.approval_status == ApprovalStatus.REJECTED:
        raise ProgramAlreadyInTargetStatus(
            message="This program is already rejected."
        )

    program.approval_status = ApprovalStatus.REJECTED
    program.approved_by = actor
    program.approved_at = timezone.now()
    program.rejection_reason = reason.strip()
    program.updated_by = actor
    program.save(update_fields=[
        "approval_status", "approved_by", "approved_at",
        "rejection_reason", "updated_by", "updated_at",
    ])

    record_audit_log(
        actor=actor,
        action="program.rejected",
        entity="programs.Program",
        entity_id=program.pk,
        extra={"reason": reason.strip()},
    )
    return program


def audit_program_updated(*, program, before, actor):
    """Record which fields of a program changed, with old and new values.

    ``before`` maps each edited field to its value before the save.
    Saving without a change records nothing.
    """
    changes = {
        field: f"{'-' if old in (None, '') else old} -> {'-' if new in (None, '') else new}"
        for field, old in before.items()
        if (new := getattr(program, field)) != old
    }
    if not changes:
        return
    record_audit_log(
        actor=actor,
        action="program.updated",
        entity="programs.Program",
        entity_id=program.pk,
        extra={"program": program.name, "changes": changes},
    )


__all__ = ["approve_program", "audit_program_updated", "reject_program"]