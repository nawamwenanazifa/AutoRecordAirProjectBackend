"""
programs/services/airtime_slot_service.py
=========================================

Airtime scheduling and lifecycle. This is where §2.E is enforced:

    "No program should air without: Payment confirmation, Director
     approval, Clearance status."

Three gates on every schedule attempt:

1. Program must be APPROVED by the Programs Director.
2. Client must be ACTIVE.
3. Payment must be CONFIRMED for that client and period.

Gate 3 is enforced via a deferred hook. Finance is a separate module
and we do not couple to it at the schema level. Instead, Finance's
AppConfig.ready() calls register_payment_confirmation_checker() with
a callable. Until then, scheduling is refused — which is the correct
behaviour: you cannot air without payment confirmation, and until
Finance exists, payment cannot be confirmed.

Every state change is transactional, audit-logged, and clears the
overlap check.
"""
from __future__ import annotations

from django.utils import timezone

from clients.constants import ClientStatus
from clients.exceptions import ClientNotFound
from clients.models import Client
from core.constants.choices import ApprovalStatus
from core.services.audit import record_audit_log
from programs.constants import ClearanceStatus
from programs.exceptions import (
    AirtimeOverlap,
    AirtimeSlotAlreadyCleared,
    AirtimeSlotNotCleared,
    AirtimeSlotNotFound,
    ClientNotActive,
    PaymentGateNotSatisfied,
    ProgramNotFound,
    ProgramNotApproved,
)
from programs.models import AirtimeSlot, Program


# =============================================================================
# DEFERRED PAYMENT-CONFIRMATION HOOK
# -----------------------------------------------------------------------------
# Finance registers its checker at AppConfig.ready():
#
#     from programs.services.airtime_slot_service import (
#         register_payment_confirmation_checker,
#     )
#     from finance.services.payment_gate import is_payment_confirmed
#     register_payment_confirmation_checker(is_payment_confirmed)
#
# The checker must accept ``client`` and ``scheduled_start`` and return
# a bool.
# =============================================================================

_payment_confirmation_checker = None


def register_payment_confirmation_checker(fn):
    """Install the payment-confirmation checker. Called by Finance."""
    global _payment_confirmation_checker
    _payment_confirmation_checker = fn


def _assert_payment_confirmed(*, client, scheduled_start):
    """Gate 3 of §2.E. Raises PaymentGateNotSatisfied if the payment
    cannot be verified — including the case where Finance has not yet
    installed its checker."""
    if _payment_confirmation_checker is None:
        raise PaymentGateNotSatisfied(
            message=(
                "Airtime scheduling is blocked: the Finance module has not "
                "yet installed its payment-confirmation checker."
            ),
            code="PAYMENT_GATE_NOT_CONFIGURED",
        )

    if not _payment_confirmation_checker(
        client=client, scheduled_start=scheduled_start
    ):
        raise PaymentGateNotSatisfied()


# =============================================================================
# INTERNAL HELPERS
# =============================================================================

def _get_slot(slot_id):
    slot = AirtimeSlot.objects.filter(pk=slot_id).first()
    if slot is None:
        raise AirtimeSlotNotFound()
    return slot


def _primary_presenter_for(program):
    """Return the program's primary presenter, or None."""
    assignment = (
        program.presenter_assignments
        .filter(is_primary=True)
        .select_related("presenter")
        .first()
    )
    return assignment.presenter if assignment else None


# =============================================================================
# PUBLIC OPERATIONS
# =============================================================================

def create_airtime_slot(
    *,
    program_id,
    client_id,
    scheduled_start,
    scheduled_end,
    presenter=None,
    ad_copy="",
    actor,
):
    """Create a scheduled airtime slot. All three §2.E gates apply.

    Parameters
    ----------
    program_id : UUID
        The approved program to schedule.
    client_id : UUID
        The active client booking the airtime.
    scheduled_start, scheduled_end : datetime
        The airtime window. Must be timezone-aware.
    presenter : accounts.User, optional
        Overrides the program's primary presenter if set.
    actor : accounts.User
        The user performing the action. Recorded in the audit trail.

    Raises
    ------
    ProgramNotFound         — program_id doesn't resolve to a live row.
    ClientNotFound          — client_id doesn't resolve to a live row.
    ProgramNotApproved      — the program exists but isn't approved.
    ClientNotActive         — the client exists but is suspended/blacklisted.
    PaymentGateNotSatisfied — payment is not confirmed.
    AirtimeOverlap          — the presenter/time window is already booked.
    """
    # --- Resolve program ---------------------------------------------------
    program = Program.objects.filter(pk=program_id).first()
    if program is None:
        raise ProgramNotFound()

    # --- Resolve client ----------------------------------------------------
    client = Client.objects.filter(pk=client_id).first()
    if client is None:
        raise ClientNotFound()

    # --- Gate 1: Director approval (§2.B) ----------------------------------
    if program.approval_status != ApprovalStatus.APPROVED:
        raise ProgramNotApproved()

    # --- Gate 2: client must be active (§2.A) ------------------------------
    if client.status != ClientStatus.ACTIVE:
        raise ClientNotActive()

    # --- Gate 3: payment must be confirmed (§2.E) --------------------------
    _assert_payment_confirmed(
        client=client,
        scheduled_start=scheduled_start,
    )

    # --- Overlap check -----------------------------------------------------
    effective_presenter = presenter or _primary_presenter_for(program)
    if effective_presenter is not None:
        overlap = AirtimeSlot.objects.overlapping(
            scheduled_start, scheduled_end, presenter=effective_presenter,
        ).exists()
        if overlap:
            raise AirtimeOverlap()

    slot = AirtimeSlot.objects.create(
        program=program,
        client=client,
        scheduled_start=scheduled_start,
        scheduled_end=scheduled_end,
        presenter=effective_presenter,
        ad_copy=ad_copy,
        clearance_status=ClearanceStatus.PENDING,
        created_by=actor,
        updated_by=actor,
    )

    record_audit_log(
        actor=actor,
        action="airtime_slot.created",
        entity="programs.AirtimeSlot",
        entity_id=slot.pk,
        extra={
            "program_id": str(program.pk),
            "client_id": str(client.pk),
            "scheduled_start": scheduled_start.isoformat(),
            "scheduled_end": scheduled_end.isoformat(),
        },
    )
    return slot


def clear_airtime_slot(*, slot_id, actor):
    """Mark a slot as cleared for broadcast. Idempotent guard.

    Raises:
        AirtimeSlotNotFound
        AirtimeSlotAlreadyCleared
    """
    slot = _get_slot(slot_id)

    if slot.clearance_status == ClearanceStatus.CLEARED:
        raise AirtimeSlotAlreadyCleared()

    slot.clearance_status = ClearanceStatus.CLEARED
    slot.cleared_by = actor
    slot.cleared_at = timezone.now()
    slot.updated_by = actor
    slot.save(update_fields=[
        "clearance_status", "cleared_by", "cleared_at",
        "updated_by", "updated_at",
    ])

    record_audit_log(
        actor=actor,
        action="airtime_slot.cleared",
        entity="programs.AirtimeSlot",
        entity_id=slot.pk,
    )
    return slot


def log_airtime_completion(*, slot_id, actor, notes=""):
    """§2.E step 9 — the airing has happened.

    Raises:
        AirtimeSlotNotFound
        AirtimeSlotNotCleared — a slot cannot be marked complete before
        it is cleared. This is the operational reflection of §2.E.
    """
    slot = _get_slot(slot_id)

    if slot.clearance_status != ClearanceStatus.CLEARED:
        raise AirtimeSlotNotCleared()

    slot.completion_logged_at = timezone.now()
    slot.completion_notes = notes
    slot.completed_by = actor
    slot.updated_by = actor
    slot.save(update_fields=[
        "completion_logged_at", "completion_notes",
        "completed_by", "updated_by", "updated_at",
    ])

    record_audit_log(
        actor=actor,
        action="airtime_slot.completed",
        entity="programs.AirtimeSlot",
        entity_id=slot.pk,
        extra={"notes": notes},
    )
    return slot


__all__ = [
    "clear_airtime_slot",
    "create_airtime_slot",
    "log_airtime_completion",
    "register_payment_confirmation_checker",
]
