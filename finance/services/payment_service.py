"""
finance/services/payment_service.py
===================================

Payment recording and confirmation (§2.C).

Workflow:

    record_payment   — log money received, unconfirmed; texts (and emails)
                       the client proof of payment straight away
    confirm_payment  — Finance signs off; generates receipt and sends
                       its number to the client;
                       recalculates invoice status; unlocks airtime
    reject_payment   — Finance refuses; soft-deletes the record

Segregation of duties: the actor who recorded a payment cannot be the
one to confirm it (``CannotConfirmOwnPayment``). Matches §5.A's
no-self-approval rule at the money level.
"""
from __future__ import annotations

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from core.constants.choices import PaymentMethod  # noqa: F401 — re-exported for callers
from core.services.audit import record_audit_log
from core.services.identifiers import generate_reference_number
from finance.constants import InvoiceStatus
from finance.exceptions import (
    CannotConfirmOwnPayment,
    CannotConfirmPaymentOnOwnInvoice,
    InvoiceAlreadyPaid,
    InvoiceCancelled,
    InvoiceNotFound,
    PaymentAlreadyConfirmed,
    PaymentExceedsInvoice,
    PaymentNotFound,
)
from finance.models import Invoice, Payment


# =============================================================================
# INTERNAL HELPERS
# =============================================================================

def _get_invoice(invoice_id):
    invoice = Invoice.objects.filter(pk=invoice_id).first()
    if invoice is None:
        raise InvoiceNotFound()
    return invoice


def _get_payment(payment_id, lock=False):
    qs = Payment.objects.select_for_update() if lock else Payment.objects
    payment = qs.filter(pk=payment_id).first()
    if payment is None:
        raise PaymentNotFound()
    return payment


def _recalculate_invoice_status(invoice):
    """Recalculate the invoice status after a payment change."""
    total = (
        invoice.payments
        .filter(confirmed_at__isnull=False, is_deleted=False)
        .aggregate(total=Sum("amount"))
        .get("total") or 0
    )

    if total >= invoice.amount:
        invoice.status = InvoiceStatus.PAID
        invoice.paid_at = invoice.paid_at or timezone.now()
    elif total > 0:
        invoice.status = InvoiceStatus.PARTIAL
    else:
        invoice.status = InvoiceStatus.ISSUED
        invoice.paid_at = None

    invoice.save(update_fields=["status", "paid_at", "updated_at"])


# =============================================================================
# PUBLIC OPERATIONS
# =============================================================================

@transaction.atomic
def record_payment(
    *,
    invoice_id,
    amount,
    method,
    received_at,
    actor,
    reference_number="",
    notes="",
):
    """Record a payment against an invoice. Unconfirmed.

    Raises:
        InvoiceNotFound
        InvoiceCancelled
        InvoiceAlreadyPaid
        PaymentExceedsInvoice
    """
    # Lock the invoice so two cashiers cannot both take the last balance.
    invoice = Invoice.objects.select_for_update().filter(pk=invoice_id).first()
    if invoice is None:
        raise InvoiceNotFound()

    if invoice.status == InvoiceStatus.CANCELLED:
        raise InvoiceCancelled()

    if invoice.status == InvoiceStatus.PAID:
        raise InvoiceAlreadyPaid()

    if amount <= 0:
        raise PaymentExceedsInvoice(message="Payment amount must be greater than zero.")

    # Payments recorded but not yet confirmed also count against the
    # balance, otherwise several pending payments could exceed the invoice.
    pending = (
        invoice.payments.filter(confirmed_at__isnull=True, is_deleted=False)
        .aggregate(total=Sum("amount")).get("total") or 0
    )
    available = invoice.outstanding_balance - pending
    if amount > available:
        raise PaymentExceedsInvoice(
            message=(
                f"Only {invoice.currency} {max(available, 0):,.0f} can still be recorded on this invoice: "
                f"{invoice.currency} {pending:,.0f} of the {invoice.outstanding_balance:,.0f} balance "
                f"is already recorded and waiting for confirmation."
                if pending else
                f"{invoice.currency} {amount:,.0f} is more than the outstanding balance "
                f"of {invoice.currency} {available:,.0f}."
            ),
        )

    payment = Payment.objects.create(
        invoice=invoice,
        amount=amount,
        currency=invoice.currency,
        method=method,
        reference_number=reference_number,
        received_at=received_at,
        recorded_by=actor,
        notes=notes,
        created_by=actor,
        updated_by=actor,
    )

    record_audit_log(
        actor=actor,
        action="payment.recorded",
        entity="finance.Payment",
        entity_id=payment.pk,
        extra={
            "invoice_id": str(invoice.pk),
            "amount": str(amount),
            "method": method,
        },
    )

    # Proof of payment to the client's registered number (and email),
    # sent the moment this transaction commits.
    from outbox.client_messages import notify_payment_received
    notify_payment_received(payment, actor=actor)
    return payment


@transaction.atomic
def confirm_payment(*, payment_id, actor):
    """Confirm a payment and generate its receipt.

    Side effects:
    - Sets ``confirmed_by``, ``confirmed_at``, ``receipt_number``.
    - Recalculates the invoice's status (PARTIAL / PAID).
    - This is the step that satisfies §2.E's payment gate for any
      airtime slot covered by the invoice.

    Raises:
        PaymentNotFound
        PaymentAlreadyConfirmed
        CannotConfirmOwnPayment — segregation of duties
    """
    payment = _get_payment(payment_id, lock=True)

    if payment.confirmed_at is not None:
        raise PaymentAlreadyConfirmed()

    if payment.recorded_by_id == actor.pk:
        raise CannotConfirmOwnPayment()

    # Maker-checker on the invoice too: the person who billed the client
    # must not also be the one who signs off the money against that bill.
    if payment.invoice.issued_by_id and payment.invoice.issued_by_id == actor.pk:
        raise CannotConfirmPaymentOnOwnInvoice()

    payment.confirmed_by = actor
    payment.confirmed_at = timezone.now()
    payment.receipt_number = generate_reference_number(
        "RCP", Payment, field="receipt_number",
    )
    payment.updated_by = actor
    payment.save(update_fields=[
        "confirmed_by", "confirmed_at", "receipt_number",
        "updated_by", "updated_at",
    ])

    _recalculate_invoice_status(payment.invoice)

    record_audit_log(
        actor=actor,
        action="payment.confirmed",
        entity="finance.Payment",
        entity_id=payment.pk,
        extra={
            "invoice_id": str(payment.invoice_id),
            "amount": str(payment.amount),
            "receipt_number": payment.receipt_number,
        },
    )

    from outbox.client_messages import notify_payment_receipt
    notify_payment_receipt(payment, actor=actor)
    return payment


@transaction.atomic
def reject_payment(*, payment_id, actor, reason):
    """Soft-delete an unconfirmed payment.

    Raises:
        PaymentNotFound
        PaymentAlreadyConfirmed
    """
    payment = _get_payment(payment_id, lock=True)

    if payment.confirmed_at is not None:
        raise PaymentAlreadyConfirmed(
            message="A confirmed payment cannot be rejected. Reverse it with a new expense or adjustment.",
        )

    payment.delete(user=actor, reason=reason or "Rejected by Finance")

    record_audit_log(
        actor=actor,
        action="payment.rejected",
        entity="finance.Payment",
        entity_id=payment.pk,
        extra={"reason": reason},
    )
    return payment


__all__ = ["confirm_payment", "record_payment", "reject_payment"]