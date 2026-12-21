"""outbox/client_messages.py — what clients are told, by SMS and email.

Finance calls these at the moment something happens:

    payment recorded    -> proof of payment, with the balance still due
    payment confirmed   -> the official receipt number
    invoice issued      -> the invoice amount and due date
    reminder (on demand)-> what is still unpaid

Each goes by SMS to the client's registered mobile number and, when the
client has an email address, by email too. ``CLIENT_SMS_ENABLED`` and
``CLIENT_EMAIL_ENABLED`` turn either channel off for clients.
"""
from __future__ import annotations

from django.conf import settings
from django.db.models import Sum
from django.utils import timezone

from outbox.constants import Purpose
from outbox.services import queue_email, queue_sms


# =============================================================================
# WORDING  (an SMS is kept near 160 characters where it can be)
# =============================================================================

def _station():
    return getattr(settings, "SMS_STATION_NAME", "") or getattr(settings, "STATION_NAME", "AutoRecords Air")


def _money(amount, currency):
    try:
        value = f"{float(amount):,.0f}"
    except (TypeError, ValueError):
        value = str(amount)
    return f"{currency} {value}"


def _when(dt):
    return timezone.localtime(dt).strftime("%d/%m/%Y %H:%M") if dt else ""


def _balance_after(payment):
    invoice = payment.invoice
    paid_or_pending = invoice.payments.filter(is_deleted=False).aggregate(t=Sum("amount")).get("t") or 0
    return max(invoice.amount - paid_or_pending, 0)


def payment_received_text(payment, balance):
    inv = payment.invoice
    text = (
        f"{_station()}: We have received {_money(payment.amount, payment.currency)} "
        f"({payment.get_method_display().lower()}) on {_when(payment.received_at)} "
        f"for invoice {inv.reference_number}. "
    )
    text += f"Balance due: {_money(balance, inv.currency)}. " if balance > 0 else "Invoice fully paid. "
    return text + "Thank you."


def payment_receipt_text(payment):
    inv = payment.invoice
    return (
        f"{_station()}: Receipt {payment.receipt_number} confirms your payment of "
        f"{_money(payment.amount, payment.currency)} for invoice {inv.reference_number}. "
        f"Balance due: {_money(max(inv.outstanding_balance, 0), inv.currency)}. Thank you."
    )


def invoice_issued_text(invoice):
    text = (
        f"{_station()}: Invoice {invoice.reference_number} for "
        f"{_money(invoice.amount, invoice.currency)} has been issued to you"
    )
    if invoice.due_at:
        text += f", due {invoice.due_at:%d/%m/%Y}"
    return text + ". Pay at our front desk. Thank you."


def invoice_reminder_text(invoice):
    text = (
        f"{_station()}: Reminder: invoice {invoice.reference_number} has "
        f"{_money(invoice.outstanding_balance, invoice.currency)} unpaid"
    )
    if invoice.due_at:
        text += f" (due {invoice.due_at:%d/%m/%Y})"
    return text + ". Please pay at our front desk. Thank you."


def _email_body(client, text):
    name = getattr(client, "display_name", "") or "Customer"
    contact = []
    phones = getattr(settings, "STATION_PHONES", [])
    emails = getattr(settings, "STATION_EMAILS", [])
    if phones:
        contact.append("Tel: " + ", ".join(phones))
    if emails:
        contact.append("Email: " + ", ".join(emails))
    footer = "\n".join(
        [getattr(settings, "STATION_NAME", ""), getattr(settings, "STATION_ADDRESS", "")] + contact
    ).strip()
    # The SMS wording starts with "<station>: "; the email has a header instead.
    prefix = f"{_station()}: "
    message = text[len(prefix):] if text.startswith(prefix) else text
    return f"Dear {name},\n\n{message}\n\n{footer}\n"


# =============================================================================
# SENDING
# =============================================================================

def _send(*, client, text, subject, purpose, entity, entity_id, actor):
    """SMS and, if the client has an address, email. Returns the SMS row."""
    sms = None
    if getattr(settings, "CLIENT_SMS_ENABLED", True):
        sms = queue_sms(
            phone=getattr(client, "phone_number", "") if client else "",
            body=text, purpose=purpose, client=client,
            entity=entity, entity_id=entity_id, actor=actor,
        )
    email = getattr(client, "email", "") if client else ""
    if email and getattr(settings, "CLIENT_EMAIL_ENABLED", True):
        queue_email(
            address=email, subject=f"{_station()}: {subject}", body=_email_body(client, text),
            purpose=purpose, client=client, entity=entity, entity_id=entity_id, actor=actor,
        )
    return sms


def notify_payment_received(payment, actor=None):
    """Proof of payment, sent the moment the money is recorded."""
    inv = payment.invoice
    return _send(
        client=inv.client, text=payment_received_text(payment, _balance_after(payment)),
        subject=f"Payment received for invoice {inv.reference_number}",
        purpose=Purpose.PAYMENT_RECEIVED, entity="finance.Payment", entity_id=payment.pk, actor=actor,
    )


def notify_payment_receipt(payment, actor=None):
    """The official receipt number, sent when the accountant confirms."""
    inv = payment.invoice
    return _send(
        client=inv.client, text=payment_receipt_text(payment),
        subject=f"Receipt {payment.receipt_number}",
        purpose=Purpose.PAYMENT_RECEIPT, entity="finance.Payment", entity_id=payment.pk, actor=actor,
    )


def notify_invoice_issued(invoice, actor=None):
    return _send(
        client=invoice.client, text=invoice_issued_text(invoice),
        subject=f"Invoice {invoice.reference_number}",
        purpose=Purpose.INVOICE_ISSUED, entity="finance.Invoice", entity_id=invoice.pk, actor=actor,
    )


def notify_invoice_reminder(invoice, actor=None):
    return _send(
        client=invoice.client, text=invoice_reminder_text(invoice),
        subject=f"Reminder: invoice {invoice.reference_number}",
        purpose=Purpose.INVOICE_REMINDER, entity="finance.Invoice", entity_id=invoice.pk, actor=actor,
    )
