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
from notifications.constants import NotificationPriority
from notifications.services import notify_user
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
    AirtimeSlotAlreadyBlocked,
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


_late_order_checker = None


def register_late_order_checker(fn):
    """Install the check for a paid order whose dates have passed. It takes
    ``enrollment`` and ``program``. Called by Finance."""
    global _late_order_checker
    _late_order_checker = fn


def is_late_order_paid(*, enrollment, program):
    return (
        enrollment is not None
        and _late_order_checker is not None
        and _late_order_checker(enrollment=enrollment, program=program)
    )


_payment_block_explainer = None


def register_payment_block_explainer(fn):
    """Install the function that words why a payment check failed. It takes
    ``client``, ``program`` and ``enrollment``. Called by Finance."""
    global _payment_block_explainer
    _payment_block_explainer = fn


def explain_payment_block(*, client, program, enrollment=None):
    if _payment_block_explainer is None:
        return ""
    return _payment_block_explainer(client=client, program=program, enrollment=enrollment)


_airing_limit_explainer = None


def register_airing_limit_explainer(fn):
    """Install the function that says why airings are more than was paid
    for. It takes ``client``, ``program``, ``starts``, ``enrollment`` and
    ``exclude_slot``, and returns "" when they are paid for. Called by
    Finance."""
    global _airing_limit_explainer
    _airing_limit_explainer = fn


def assert_airings_paid_for(*, client, program, starts, enrollment=None, exclude_slot=None):
    """A payment covers a number of airings, not everything in its dates."""
    if client.is_station or _airing_limit_explainer is None:
        return
    problem = _airing_limit_explainer(
        client=client, program=program, starts=starts, enrollment=enrollment, exclude_slot=exclude_slot,
    )
    if problem:
        raise PaymentGateNotSatisfied(message=problem, code="AIRINGS_NOT_PAID_FOR")


def _assert_payment_confirmed(*, client, scheduled_start, program=None, enrollment=None):
    """Gate 3 of §2.E. Raises PaymentGateNotSatisfied if the payment
    cannot be verified — including the case where Finance has not yet
    installed its checker. The station's own programs have no payment."""
    if client.is_station:
        return
    if _payment_confirmation_checker is None:
        raise PaymentGateNotSatisfied(
            message=(
                "Airtime scheduling is blocked: the Finance module has not "
                "yet installed its payment-confirmation checker."
            ),
            code="PAYMENT_GATE_NOT_CONFIGURED",
        )

    if not _payment_confirmation_checker(
        client=client, scheduled_start=scheduled_start, program=program, enrollment=enrollment,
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
    client is active, and the order (if any) is ready for scheduling.

    Without a client it is the station's own program: nobody pays for it,
    so the payment gates don't apply. It still has to be cleared to air."""
    # --- Resolve program ---------------------------------------------------
    program = Program.objects.filter(pk=program_id).first()
    if program is None:
        raise ProgramNotFound()

    # --- Resolve client ----------------------------------------------------
    # Locked, so two bookings cannot both use the client's last paid airing.
    if client_id is None:
        client = Client.objects.station()
    else:
        client = Client.objects.select_for_update().filter(pk=client_id).first()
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
    client_id : UUID or None
        The active client booking the airtime. None for the station's own
        program.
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
        enrollment=enrollment,
    )
    assert_airings_paid_for(
        client=client, program=program, starts=[scheduled_start], enrollment=enrollment,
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
    notify_scheduled([slot], actor=actor)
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
    try:
        _assert_payment_confirmed(
            client=client, scheduled_start=slot.scheduled_start, program=program, enrollment=slot.enrollment,
        )
    except PaymentGateNotSatisfied:
        # A booking may have moved a paid order to new dates.
        if slot.booking_id is None or not is_late_order_paid(enrollment=slot.enrollment, program=program):
            raise


def _assert_slot_paid_for(slot):
    Client.objects.select_for_update().filter(pk=slot.client_id).first()
    assert_airings_paid_for(
        client=slot.client, program=slot.program, starts=[slot.scheduled_start],
        enrollment=slot.enrollment, exclude_slot=slot.pk,
    )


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
    slot = _clear(slot_id, actor=actor)
    _notify_cleared([slot], actor=actor)
    return slot


def _clear(slot_id, *, actor):
    slot = _lock_slot(slot_id)
    if slot.clearance_status == ClearanceStatus.CLEARED:
        raise AirtimeSlotAlreadyCleared()
    _assert_still_airable(slot)
    if slot.clearance_status == ClearanceStatus.BLOCKED:
        # Off air it gave up its place, which another airing may have taken.
        _assert_slot_paid_for(slot)

    slot.clearance_status = ClearanceStatus.CLEARED
    slot.cleared_by = actor
    slot.cleared_at = timezone.now()
    slot.block_reason = ""
    slot.updated_by = actor
    slot.save(update_fields=[
        "clearance_status", "cleared_by", "cleared_at", "block_reason",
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
        .filter(booking_id=slot.booking_id).order_by("scheduled_start").values_list("pk", flat=True)
    )
    if not pending:
        raise AirtimeSlotAlreadyCleared()
    _notify_cleared([_clear(pk, actor=actor) for pk in pending], actor=actor)
    return _get_slot(slot_id)


def _notify_presenter(presenter, slot, *, title, message, actor, priority=NotificationPriority.NORMAL, email=True):
    if presenter is None or presenter.pk == actor.pk:
        return
    notify_user(
        recipient=presenter, actor=actor, title=title, message=message,
        link="/presenter", priority=priority, email=email,
        entity="programs.AirtimeSlot", entity_id=slot.pk,
    )


def _when(value):
    return timezone.localtime(value).strftime("%a %d %b, %H:%M")


def _notify_presenters_of(slots, *, title, message, actor, **options):
    """Tell each presenter once about all their airings in ``slots``.

    ``title`` and ``message`` may use {what}, the program and client, and
    {when}, the first times and how many more there are.
    """
    by_presenter = {}
    for slot in slots:
        by_presenter.setdefault(slot.presenter or slot.program.presenter, []).append(slot)
    for presenter, theirs in by_presenter.items():
        times = ", ".join(_when(s.scheduled_start) for s in theirs[:3])
        names = {
            "what": f"{theirs[0].program.name} for {theirs[0].client.display_name}",
            "client": theirs[0].client.display_name,
            "when": f"{times} and {len(theirs) - 3} more" if len(theirs) > 3 else times,
        }
        _notify_presenter(
            presenter, theirs[0], actor=actor, title=title.format(**names), message=message.format(**names), **options,
        )


def notify_scheduled(slots, *, actor):
    """Airings were booked. In the app only: it may still change until it
    is cleared, and clearing sends the real notice."""
    _notify_presenters_of(
        slots, actor=actor, email=False,
        title="New airings for you: {client}" if len(slots) > 1 else "New airing for you: {client}",
        message="You present {what} on {when}. Wait until it is cleared before you air it.",
    )


def _notify_cleared(slots, *, actor):
    """§2.E step 7: the presenter is notified once scheduling is approved."""
    _notify_presenters_of(
        slots, actor=actor, title="Cleared to air: {client}", message="You can air {what} on {when}.",
    )


@transaction.atomic
def block_airtime_slot(*, slot_id, reason, actor):
    """Take a slot off air until someone clears it again.

    A blocked slot cannot be logged as aired. Clearing it runs the §2.E
    gates again, so it only goes back on air if it still qualifies.

    Raises:
        AirtimeSlotNotFound
        AirtimeSlotAlreadyCompleted — it already went to air
        AirtimeSlotAlreadyBlocked
    """
    slot = _lock_slot(slot_id)
    if slot.completion_logged_at is not None:
        raise AirtimeSlotAlreadyCompleted()
    if slot.clearance_status == ClearanceStatus.BLOCKED:
        raise AirtimeSlotAlreadyBlocked()

    _take_off_air(slot, actor=actor, reason=reason)
    _notify_presenter(
        slot.presenter or slot.program.presenter, slot, actor=actor, priority=NotificationPriority.HIGH,
        title=f"Off air: {slot.program.name}",
        message=f"Do not air {slot.client.display_name} on {_when(slot.scheduled_start)}. Reason: {reason}",
    )
    return slot


def _take_off_air(slot, *, actor, reason):
    previous = slot.clearance_status
    slot.clearance_status = ClearanceStatus.BLOCKED
    slot.cleared_by = None
    slot.cleared_at = None
    slot.block_reason = reason
    slot.updated_by = actor
    slot.save(update_fields=[
        "clearance_status", "cleared_by", "cleared_at", "block_reason",
        "updated_by", "updated_at",
    ])
    record_audit_log(
        actor=actor,
        action="airtime_slot.blocked",
        entity="programs.AirtimeSlot",
        entity_id=slot.pk,
        extra={"reason": reason, "previous_status": previous},
    )


@transaction.atomic
def take_airings_off_air(*, slot_ids, reason, actor):
    """Take several airings off air for one reason, and tell each
    presenter once. Airings already off air or aired are left alone.
    Returns how many were taken off."""
    slots = list(
        AirtimeSlot.objects.select_for_update(of=("self",))
        .select_related("program__presenter", "client", "presenter")
        .filter(pk__in=slot_ids, completion_logged_at__isnull=True)
        .exclude(clearance_status=ClearanceStatus.BLOCKED)
        .order_by("scheduled_start")
    )
    for slot in slots:
        _take_off_air(slot, actor=actor, reason=reason)
    _notify_presenters_of(
        slots, actor=actor, priority=NotificationPriority.HIGH, title="Off air: {client}",
        message="Do not air {what} on {when}. Reason: " + reason.replace("{", "{{").replace("}", "}}"),
    )
    return len(slots)


@transaction.atomic
def change_airtime_slot(*, slot_id, actor, scheduled_start=None, scheduled_end=None, presenter=None, ad_copy=None):
    """Move one airing, give it to another presenter, or correct its script.

    Only what is passed changes. A new time must be in the future and runs
    the §2.E gates again for the new date; that also covers a missed
    airing being given a new time. The slot keeps its clearance, because
    only people who may clear a slot may change it.

    Raises:
        AirtimeSlotNotFound
        AirtimeSlotAlreadyCompleted
        ValidationError — the new time has already passed
        ProgramNotApproved / ClientNotActive / PaymentGateNotSatisfied
        AirtimeOverlap — the presenter is busy at that time
    """
    slot = _lock_slot(slot_id)
    if slot.completion_logged_at is not None:
        raise AirtimeSlotAlreadyCompleted()

    old_presenter = slot.presenter
    old_start = slot.scheduled_start
    start = scheduled_start or slot.scheduled_start
    end = scheduled_end or start + (slot.scheduled_end - slot.scheduled_start)
    new = {
        "scheduled_start": start,
        "scheduled_end": end,
        "presenter": presenter or slot.presenter,
        "ad_copy": slot.ad_copy if ad_copy is None else ad_copy,
    }
    changed = [field for field, value in new.items() if getattr(slot, field) != value]
    if not changed:
        return slot

    moved = "scheduled_start" in changed or "scheduled_end" in changed
    if end <= start:
        raise ValidationError(message="The end time must be after the start time.")
    if moved and start < timezone.now():
        raise ValidationError(message="Choose a time that has not passed yet.")
    for field in changed:
        setattr(slot, field, new[field])
    if moved:
        _assert_still_airable(slot)
        # On another day, a different invoice may have to pay for it.
        if (
            slot.enrollment_id is None and slot.clearance_status != ClearanceStatus.BLOCKED
            and timezone.localtime(start).date() != timezone.localtime(old_start).date()
        ):
            _assert_slot_paid_for(slot)
    if slot.presenter is not None and (moved or "presenter" in changed):
        if AirtimeSlot.objects.overlapping(
            start, end, presenter=slot.presenter, exclude_pk=slot.pk,
        ).exists():
            raise AirtimeOverlap()

    slot.updated_by = actor
    slot.save(update_fields=[*changed, "updated_by", "updated_at"])
    record_audit_log(
        actor=actor,
        action="airtime_slot.changed",
        entity="programs.AirtimeSlot",
        entity_id=slot.pk,
        extra={
            "changed": changed,
            "previous_start": old_start.isoformat(),
            "scheduled_start": start.isoformat(),
            "previous_presenter_id": old_presenter.pk if old_presenter else None,
            "presenter_id": slot.presenter_id,
        },
    )

    what = f"{slot.program.name} for {slot.client.display_name}"
    if "presenter" in changed:
        _notify_presenter(
            old_presenter, slot, actor=actor, title="An airing was given to someone else",
            message=f"You no longer present {what} on {_when(old_start)}.",
        )
        _notify_presenter(
            slot.presenter, slot, actor=actor, title="New airing for you",
            message=f"You present {what} on {_when(start)}.",
        )
    elif moved:
        _notify_presenter(
            slot.presenter or slot.program.presenter, slot, actor=actor, title="Airing moved",
            message=f"{what} moved from {_when(old_start)} to {_when(start)}.",
        )
    else:
        _notify_presenter(
            slot.presenter or slot.program.presenter, slot, actor=actor, title="Script changed",
            message=f"The script for {what} on {_when(start)} was changed.",
        )
    return slot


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
    if slot.client.is_station:
        raise ValidationError(message="This is the station's own program, so there is no customer to confirm it.")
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
    "block_airtime_slot",
    "change_airtime_slot",
    "clear_airtime_booking",
    "clear_airtime_slot",
    "record_customer_confirmation",
    "create_airtime_slot",
    "log_airtime_completion",
    "register_payment_confirmation_checker",
    "take_airings_off_air",
]
