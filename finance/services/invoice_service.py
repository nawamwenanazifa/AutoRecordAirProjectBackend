"""
finance/services/invoice_service.py
===================================

Invoice lifecycle. Two public operations:

    issue_invoice   — create an invoice in ISSUED state
    cancel_invoice  — withdraw an invoice before payment

The invoice's ``period_start``/``period_end`` is what the payment gate
in programs uses to decide whether a scheduled airtime is covered.
"""
from __future__ import annotations

from django.utils import timezone

from clients.exceptions import ClientNotFound
from clients.models import Client
from core.services.audit import record_audit_log
from core.services.identifiers import generate_reference_number
from finance.constants import InvoiceStatus
from finance.exceptions import (
    InvoiceAlreadyInStatus,
    InvoiceNotFound,
)
from finance.models import Invoice


# =============================================================================
# PUBLIC OPERATIONS
# =============================================================================

def issue_invoice(
    *,
    client_id,
    category,
    amount,
    currency,
    period_start,
    period_end,
    due_at=None,
    description="",
    actor,
    program_id=None,
    department_id=None,
):
    """Create an invoice in ISSUED state.

    Parameters
    ----------
    client_id : UUID
        The billed client.
    category : RevenueCategory value
    amount : Decimal
    currency : str
    period_start, period_end : date
    due_at : date, optional
    description : str, optional
    actor : accounts.User

    Raises
    ------
    ClientNotFound — client_id doesn't resolve to a live row.
    """
    client = Client.objects.filter(pk=client_id).first()
    if client is None:
        raise ClientNotFound()

    reference = generate_reference_number("INV", Invoice)

    invoice = Invoice.objects.create(
        reference_number=reference,
        client=client,
        category=category,
        description=description,
        program_id=program_id,
        department_id=department_id,
        amount=amount,
        currency=currency,
        period_start=period_start,
        period_end=period_end,
        status=InvoiceStatus.ISSUED,
        issued_at=timezone.now(),
        due_at=due_at,
        issued_by=actor,
        created_by=actor,
        updated_by=actor,
    )

    record_audit_log(
        actor=actor,
        action="invoice.issued",
        entity="finance.Invoice",
        entity_id=invoice.pk,
        extra={
            "client_id": str(client.pk),
            "amount": str(amount),
            "reference_number": reference,
        },
    )

    # Tell the client straight away, by SMS and email.
    from outbox.client_messages import notify_invoice_issued
    notify_invoice_issued(invoice, actor=actor)
    return invoice


def cancel_invoice(*, invoice_id, actor, reason):
    """Cancel an invoice. Only allowed before any payment is confirmed."""
    invoice = Invoice.objects.filter(pk=invoice_id).first()
    if invoice is None:
        raise InvoiceNotFound()

    if invoice.status == InvoiceStatus.CANCELLED:
        raise InvoiceAlreadyInStatus(message="This invoice is already cancelled.")

    if invoice.confirmed_paid_total > 0:
        from core.exceptions import BusinessRuleViolation
        raise BusinessRuleViolation(
            message="This invoice has confirmed payments and cannot be cancelled.",
            code="FINANCE_INVOICE_HAS_PAYMENTS",
        )

    invoice.status = InvoiceStatus.CANCELLED
    invoice.cancelled_by = actor
    invoice.cancelled_at = timezone.now()
    invoice.cancelled_reason = reason or ""
    invoice.updated_by = actor
    invoice.save(update_fields=[
        "status", "cancelled_by", "cancelled_at",
        "cancelled_reason", "updated_by", "updated_at",
    ])

    record_audit_log(
        actor=actor,
        action="invoice.cancelled",
        entity="finance.Invoice",
        entity_id=invoice.pk,
        extra={"reason": reason},
    )
    return invoice


__all__ = ["cancel_invoice", "issue_invoice"]