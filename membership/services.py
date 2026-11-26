"""
applications/membership/services.py
===================================

Write-side helpers for the Membership application.

This is where the Membership application orchestrates the underlying
Finance and Programs modules. Each function here corresponds to one
step of the §2.E workflow — Reception registers client → invoice →
payment → confirm → schedule → clear → complete — and delegates the
actual business logic to the wrapped service.

Delegation policy
-----------------
The Membership application NEVER reimplements a rule. If the underlying
finance service refuses an overpayment, Membership lets it raise the
error. If the programs service's payment gate refuses scheduling,
Membership lets it raise. The application's job is:
    1. Cross-reference the client
    2. Call the right underlying service
    3. Translate the underlying exceptions to Membership exceptions
       where the caller benefits from the application-level name

Transaction policy
------------------
Every write is wrapped in ``@transaction.atomic``. The underlying
services are themselves atomic — nested atomic blocks are fine in
Django, they use savepoints.
"""
from __future__ import annotations

from django.db import transaction

from clients.models import Client
from core.exceptions import BusinessRuleViolation
from core.services.audit import record_audit_log
from finance.models import Invoice, Payment
from finance.services import (
    confirm_payment as finance_confirm_payment,
    issue_invoice as finance_issue_invoice,
    record_payment as finance_record_payment,
)
from programs.models import AirtimeSlot, Program
from programs.services import (
    clear_airtime_slot as programs_clear_airtime_slot,
    create_airtime_slot as programs_create_airtime_slot,
    log_airtime_completion as programs_log_airtime_completion,
)

from membership.exceptions import (
    MembershipClientNotActive,
    MembershipNotFound,
)
from membership.selectors import _get_client_or_none


# =============================================================================
# INTERNAL HELPERS
# =============================================================================

def _get_client_or_raise(client_id):
    client = _get_client_or_none(client_id)
    if client is None:
        raise MembershipNotFound()
    return client


def _assert_client_active(client):
    """§2.A — a suspended or blacklisted client cannot be booked."""
    from clients.constants import ClientStatus
    if client.status != ClientStatus.ACTIVE:
        raise MembershipClientNotActive()


# =============================================================================
# PUBLIC OPERATIONS — INVOICE + PAYMENT
# -----------------------------------------------------------------------------
# The financial side of a membership. These wrap finance.services and
# add the client-status check the Membership application cares about.
# =============================================================================

@transaction.atomic
def create_membership_invoice(
    *,
    client_id,
    amount,
    currency,
    period_start,
    period_end,
    description,
    actor,
    category=None,
    due_at=None,
):
    """Issue an invoice to a client for a period of airtime.

    Delegates to ``finance.services.issue_invoice`` after checking the
    client is active. The invoice is created in ISSUED state.

    Raises
    ------
    MembershipNotFound        — client id doesn't resolve
    MembershipClientNotActive — client is suspended or blacklisted
    """
    client = _get_client_or_raise(client_id)
    _assert_client_active(client)

    if category is None:
        from finance.constants import RevenueCategory
        category = RevenueCategory.ADVERTISEMENT

    return finance_issue_invoice(
        client_id=client.pk,
        category=category,
        amount=amount,
        currency=currency,
        period_start=period_start,
        period_end=period_end,
        due_at=due_at,
        description=description,
        actor=actor,
    )


@transaction.atomic
def record_membership_payment(
    *,
    invoice_id,
    amount,
    method,
    received_at,
    actor,
    reference_number="",
    notes="",
):
    """Record a payment against a membership invoice. Unconfirmed.

    Delegates to ``finance.services.record_payment``.
    """
    return finance_record_payment(
        invoice_id=invoice_id,
        amount=amount,
        method=method,
        received_at=received_at,
        actor=actor,
        reference_number=reference_number,
        notes=notes,
    )


@transaction.atomic
def confirm_membership_payment(*, payment_id, actor):
    """Confirm a payment. This unlocks airtime scheduling for the
    client (§2.E gate 3).

    Delegates to ``finance.services.confirm_payment``.
    """
    return finance_confirm_payment(payment_id=payment_id, actor=actor)


# =============================================================================
# PUBLIC OPERATIONS — AIRTIME
# -----------------------------------------------------------------------------
# The operational side of a membership. These wrap programs.services
# and add the Membership application's audit attribution.
# =============================================================================

@transaction.atomic
def schedule_membership_airtime(
    *,
    program_id,
    client_id,
    scheduled_start,
    scheduled_end,
    actor,
    presenter=None,
):
    """Schedule an airtime slot for a client.

    Delegates to ``programs.services.create_airtime_slot``, which
    enforces the three §2.E gates:

        1. Program must be APPROVED by the Programs Director.
        2. Client must be ACTIVE.
        3. Payment must be CONFIRMED for the scheduled window.

    Any failure raises from the underlying service with the same
    error code — Membership does not re-raise because the underlying
    codes are already correct.

    Raises
    ------
    programs.exceptions.ProgramNotApproved
    programs.exceptions.ClientNotActive
    programs.exceptions.PaymentGateNotSatisfied
    programs.exceptions.AirtimeOverlap
    """
    client = _get_client_or_raise(client_id)

    slot = programs_create_airtime_slot(
        program_id=program_id,
        client_id=client.pk,
        scheduled_start=scheduled_start,
        scheduled_end=scheduled_end,
        presenter=presenter,
        actor=actor,
    )

    record_audit_log(
        actor=actor,
        action="membership.airtime.scheduled",
        entity="membership.Membership",
        entity_id=slot.pk,
        extra={
            "client_id": str(client.pk),
            "program_id": str(program_id),
            "scheduled_start": scheduled_start.isoformat(),
        },
    )
    return slot


@transaction.atomic
def clear_membership_airtime(*, slot_id, actor):
    """Mark a slot as cleared for broadcast (§2.E clearance).

    Delegates to ``programs.services.clear_airtime_slot``.
    """
    slot = programs_clear_airtime_slot(slot_id=slot_id, actor=actor)

    record_audit_log(
        actor=actor,
        action="membership.airtime.cleared",
        entity="membership.Membership",
        entity_id=slot.pk,
        extra={"client_id": str(slot.client_id)},
    )
    return slot


@transaction.atomic
def complete_membership_airtime(*, slot_id, actor, notes=""):
    """Log completion of a broadcast (§2.E step 9).

    Delegates to ``programs.services.log_airtime_completion``.
    """
    slot = programs_log_airtime_completion(
        slot_id=slot_id, actor=actor, notes=notes,
    )

    record_audit_log(
        actor=actor,
        action="membership.airtime.completed",
        entity="membership.Membership",
        entity_id=slot.pk,
        extra={"client_id": str(slot.client_id), "notes": notes},
    )
    return slot


__all__ = [
    "clear_membership_airtime",
    "complete_membership_airtime",
    "confirm_membership_payment",
    "create_membership_invoice",
    "record_membership_payment",
    "schedule_membership_airtime",
]