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

from django.db import transaction
from django.utils import timezone

from clients.constants import ClientStatus
from clients.exceptions import ClientNotFound
from clients.models import Client
from core.constants.choices import ApprovalStatus
from core.exceptions import PermissionDenied, ValidationError
from core.services.audit import record_audit_log
from programs.constants import (
    ClearanceStatus,
    ConfirmationChannel,
    CustomerConfirmationStatus,
)
from programs.exceptions import (
    AirtimeSlotAlreadyCompleted,
    AirtimeSlotNotAired,
    CustomerConfirmationLocked,
    EnrollmentNotSchedulable,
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


def _assert_payment_confirmed(*, client, scheduled_start, program=None):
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
        client=client, scheduled_start=scheduled_start, program=program,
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


def resolve_schedulable(*, program_id, client_id, enrollment_id=None):
    """Load the program, client and order of a scheduling request and run
    the gates that don't depend on the date: the program is approved, the
    client is active, and the order (if any) is ready for scheduling."""
    # --- Resolve program ---------------------------------------------------
    program = Program.objects.filter(pk=program_id).first()
    if program is None:
        raise ProgramNotFound()

    # --- Resolve client ----------------------------------------------------
    client = Client.objects.filter(pk=client_id).first()
    if client is None:
        raise ClientNotFound()

    # --- Resolve the order being fulfilled, if any ---------------------------
    enrollment = None
    if enrollment_id is not None:
        from products.models import Enrollment, EnrollmentStatus

        enrollment = (
            Enrollment.objects.select_for_update()
            .filter(pk=enrollment_id, client_id=client.pk)
            .first()
        )
        if enrollment is None or enrollment.status not in (
            EnrollmentStatus.READY_FOR_SCHEDULING, EnrollmentStatus.SCHEDULED,
        ):
            raise EnrollmentNotSchedulable()

    # --- Gate 1: Director approval (§2.B) ----------------------------------
    if program.approval_status != ApprovalStatus.APPROVED:
        raise ProgramNotApproved()

    # --- Gate 2: client must be active (§2.A) ------------------------------
    if client.status != ClientStatus.ACTIVE:
        raise ClientNotActive()

    return program, client, enrollment


def mark_enrollment_scheduled(enrollment, *, actor):
    from products.models import EnrollmentStatus

    if enrollment is not None and enrollment.status != EnrollmentStatus.SCHEDULED:
        enrollment.status = EnrollmentStatus.SCHEDULED
        enrollment.updated_by = actor
        enrollment.save(update_fields=["status", "updated_by", "updated_at"])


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

@transaction.atomic
def create_airtime_slot(
    *,
    program_id,
    client_id,
    scheduled_start,
    scheduled_end,
    presenter=None,
    ad_copy="",
    enrollment_id=None,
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
    enrollment_id : UUID, optional
        The client order this airing fulfils. It must belong to the same
        client and be ready for scheduling (or already scheduled, for an
        order that airs more than once). A ready order moves to
        Scheduled in the same transaction.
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
    program, client, enrollment = resolve_schedulable(
        program_id=program_id, client_id=client_id, enrollment_id=enrollment_id,
    )

    # --- Gate 3: payment must be confirmed (§2.E) --------------------------
    _assert_payment_confirmed(
        client=client,
        scheduled_start=scheduled_start,
        program=program,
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
        enrollment=enrollment,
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
            "enrollment_id": enrollment.pk if enrollment else None,
        },
    )

    mark_enrollment_scheduled(enrollment, actor=actor)
    return slot


def _assert_still_airable(slot):
    """Re-check the three §2.E gates on an existing slot.

    Scheduling checks them once, but things change between booking and
    airing: a refund can be paid out, a client suspended, a program
    rejected. Clearing and logging a slot both call this, so a slot
    that no longer qualifies cannot be cleared or recorded as aired.
    """
    program = slot.program
    client = slot.client
    if program.approval_status != ApprovalStatus.APPROVED:
        raise ProgramNotApproved()
    if client.status != ClientStatus.ACTIVE:
        raise ClientNotActive()
    _assert_payment_confirmed(client=client, scheduled_start=slot.scheduled_start, program=program)


def _lock_slot(slot_id):
    slot = (
        AirtimeSlot.objects.select_for_update()
        .select_related("program", "client")
        .filter(pk=slot_id)
        .first()
    )
    if slot is None:
        raise AirtimeSlotNotFound()
    return slot


@transaction.atomic
def clear_airtime_slot(*, slot_id, actor):
    """Mark a slot cleared to air (§2.E "Clearance status").

    Raises:
        AirtimeSlotNotFound
        AirtimeSlotAlreadyCleared
        ProgramNotApproved / ClientNotActive / PaymentGateNotSatisfied
    """
    slot = _lock_slot(slot_id)
    if slot.clearance_status == ClearanceStatus.CLEARED:
        raise AirtimeSlotAlreadyCleared()
    _assert_still_airable(slot)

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
        extra={"program_id": slot.program_id, "client_id": slot.client_id},
    )
    return slot


@transaction.atomic
def clear_airtime_booking(*, slot_id, actor):
    """Clear every airing still pending in the booking ``slot_id`` belongs
    to. All or nothing: if one no longer qualifies, none are cleared."""
    slot = _get_slot(slot_id)
    if slot.booking_id is None:
        return clear_airtime_slot(slot_id=slot_id, actor=actor)
    pending = list(
        AirtimeSlot.objects.pending_clearance()
        .filter(booking_id=slot.booking_id).values_list("pk", flat=True)
    )
    if not pending:
        raise AirtimeSlotAlreadyCleared()
    for pk in pending:
        clear_airtime_slot(slot_id=pk, actor=actor)
    return _get_slot(slot_id)


@transaction.atomic
def log_airtime_completion(*, slot_id, actor, notes="", restrict_to_own=False):
    """Record that a cleared slot aired (§2.E "Program airs → Completion logged").

    ``restrict_to_own`` is set for presenters/producers: they may only
    log slots they present.

    Raises:
        AirtimeSlotNotFound
        AirtimeSlotNotCleared — a slot cannot be marked complete before
        it is cleared. This is the operational reflection of §2.E.
        AirtimeSlotAlreadyCompleted
        PermissionDenied — not the presenter of this slot
        ProgramNotApproved / ClientNotActive / PaymentGateNotSatisfied
    """
    slot = _lock_slot(slot_id)
    if restrict_to_own and actor.pk not in {slot.presenter_id, slot.program.presenter_id, slot.program.producer_id}:
        raise PermissionDenied(message="You can only log airtime for programs you present or produce.")
    if slot.clearance_status != ClearanceStatus.CLEARED:
        raise AirtimeSlotNotCleared()
    if slot.completion_logged_at is not None:
        raise AirtimeSlotAlreadyCompleted()
    _assert_still_airable(slot)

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


@transaction.atomic
def record_customer_confirmation(
    *, slot_id, actor, status, channel, contact_name="", note="",
):
    """Record the customer's word on an aired show (the customer show log).

    The customer either confirms the show was done or disputes it. Staff
    record what the customer said, how it reached them and who said it.
    A dispute can later be turned into a confirmation once resolved; a
    confirmation is final.

    Raises:
        AirtimeSlotNotFound
        AirtimeSlotNotAired        — the show has not been logged as aired
        CustomerConfirmationLocked — the customer already confirmed it
        ValidationError            — bad status or channel, or a dispute with no note
    """
    if status not in (CustomerConfirmationStatus.CONFIRMED, CustomerConfirmationStatus.DISPUTED):
        raise ValidationError(message="Status must be 'confirmed' or 'disputed'.")
    if channel not in ConfirmationChannel.values:
        raise ValidationError(message="Say how the customer confirmed (phone, in person, SMS, WhatsApp or email).")
    note = (note or "").strip()
    if status == CustomerConfirmationStatus.DISPUTED and not note:
        raise ValidationError(message="Write down what the customer disputes.")

    slot = _lock_slot(slot_id)
    if slot.completion_logged_at is None:
        raise AirtimeSlotNotAired()
    if slot.customer_confirmation_status == CustomerConfirmationStatus.CONFIRMED:
        raise CustomerConfirmationLocked()

    slot.customer_confirmation_status = status
    slot.customer_confirmed_at = timezone.now()
    slot.customer_contact_name = (contact_name or "").strip()[:150]
    slot.customer_confirmation_channel = channel
    slot.customer_confirmation_note = note
    slot.customer_confirmation_recorded_by = actor
    slot.updated_by = actor
    slot.save(update_fields=[
        "customer_confirmation_status", "customer_confirmed_at",
        "customer_contact_name", "customer_confirmation_channel",
        "customer_confirmation_note", "customer_confirmation_recorded_by",
        "updated_by", "updated_at",
    ])
    record_audit_log(
        actor=actor,
        action=f"airtime_slot.customer_{status}",
        entity="programs.AirtimeSlot",
        entity_id=slot.pk,
        extra={"client_id": str(slot.client_id), "channel": channel, "note": note},
    )
    return slot


__all__ = [
    "clear_airtime_booking",
    "clear_airtime_slot",
    "record_customer_confirmation",
    "create_airtime_slot",
    "log_airtime_completion",
    "register_payment_confirmation_checker",
]
