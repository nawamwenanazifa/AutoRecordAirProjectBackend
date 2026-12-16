"""sms/services.py — queue and deliver client text messages.

``queue_sms`` stores the message and schedules delivery for right after
the surrounding transaction commits, so a rolled-back payment never
texts anyone. Delivery runs on a short-lived background thread, so the
cashier's request is not held up by the provider; set
``SMS_SEND_IN_BACKGROUND=False`` to send inline (tests, debugging).

The ``notify_*`` helpers are what finance calls.
"""
from __future__ import annotations

import logging
import threading

from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone

from sms import templates
from sms.backends import get_backend
from sms.constants import MAX_ATTEMPTS, SmsPurpose, SmsStatus
from sms.models import SmsMessage
from sms.phone import normalize_phone

logger = logging.getLogger("sms")


def sms_enabled():
    return bool(getattr(settings, "SMS_ENABLED", True))


# =============================================================================
# DELIVERY
# =============================================================================

def deliver(sms_id):
    """Send one queued or failed message now. Returns the row."""
    sms = SmsMessage.objects.filter(pk=sms_id).first()
    if sms is None or sms.status in (SmsStatus.SENT, SmsStatus.SKIPPED):
        return sms

    backend = get_backend()
    try:
        result = backend.send(sms.to, sms.body)
    except Exception as exc:  # noqa: BLE001 — a provider bug must not escape
        logger.exception("SMS backend crashed sending %s", sms.pk)
        from sms.backends import SendResult
        result = SendResult(ok=False, error=f"{type(exc).__name__}: {exc}")

    sms.attempts += 1
    sms.provider = getattr(backend, "name", "")
    if result.ok:
        sms.status = SmsStatus.SENT
        sms.provider_message_id = result.message_id[:100]
        sms.sent_at = timezone.now()
        sms.error = ""
    else:
        sms.status = SmsStatus.FAILED
        sms.error = result.error[:1000]
        logger.warning("SMS %s to %s failed: %s", sms.pk, sms.to, result.error)
    sms.save(update_fields=[
        "attempts", "provider", "status", "provider_message_id", "sent_at", "error", "updated_at",
    ])
    return sms


def _deliver_in_thread(sms_id):
    def run():
        try:
            deliver(sms_id)
        finally:
            close_old_connections()

    threading.Thread(target=run, name=f"sms-{sms_id}", daemon=True).start()


def _schedule(sms_id):
    if getattr(settings, "SMS_SEND_IN_BACKGROUND", True):
        transaction.on_commit(lambda: _deliver_in_thread(sms_id))
    else:
        transaction.on_commit(lambda: deliver(sms_id))


def retry_pending(limit=100):
    """Re-send queued or failed messages that have attempts left."""
    ids = list(
        SmsMessage.objects.filter(
            status__in=[SmsStatus.QUEUED, SmsStatus.FAILED], attempts__lt=MAX_ATTEMPTS,
        ).order_by("created_at").values_list("pk", flat=True)[:limit]
    )
    return [deliver(pk) for pk in ids]


# =============================================================================
# QUEUEING
# =============================================================================

def queue_sms(*, phone, body, purpose, client=None, entity="", entity_id="", actor=None):
    """Store a message and send it once the current transaction commits.

    A message that cannot be sent (SMS off, or no usable number) is still
    stored, as SKIPPED with the reason, so staff can see why.
    """
    to = normalize_phone(phone)
    reason = ""
    if not sms_enabled():
        reason = "SMS is turned off (SMS_ENABLED=False)."
    elif not to:
        reason = f"No valid phone number for the client ({phone or 'none'})."

    sms = SmsMessage.objects.create(
        client=client,
        to=to,
        body=body,
        purpose=purpose,
        entity=entity,
        entity_id=str(entity_id) if entity_id else "",
        status=SmsStatus.SKIPPED if reason else SmsStatus.QUEUED,
        error=reason,
        created_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    if not reason:
        _schedule(sms.pk)
    return sms


def latest_for(entity, entity_id, purposes=None):
    qs = SmsMessage.objects.filter(entity=entity, entity_id=str(entity_id))
    if purposes:
        qs = qs.filter(purpose__in=purposes)
    return qs.order_by("-created_at").first()


# =============================================================================
# WHAT FINANCE CALLS
# =============================================================================

def _client_phone(client):
    return getattr(client, "phone_number", "") if client else ""


def notify_payment_received(payment, actor=None):
    """Proof of payment, sent the moment the money is recorded."""
    from django.db.models import Sum

    invoice = payment.invoice
    paid_or_pending = (
        invoice.payments.filter(is_deleted=False).aggregate(t=Sum("amount")).get("t") or 0
    )
    balance = max(invoice.amount - paid_or_pending, 0)
    return queue_sms(
        phone=_client_phone(invoice.client),
        body=templates.payment_received(payment, balance),
        purpose=SmsPurpose.PAYMENT_RECEIVED,
        client=invoice.client,
        entity="finance.Payment",
        entity_id=payment.pk,
        actor=actor,
    )


def notify_payment_receipt(payment, actor=None):
    """The official receipt number, sent when the accountant confirms."""
    invoice = payment.invoice
    return queue_sms(
        phone=_client_phone(invoice.client),
        body=templates.payment_receipt(payment),
        purpose=SmsPurpose.PAYMENT_RECEIPT,
        client=invoice.client,
        entity="finance.Payment",
        entity_id=payment.pk,
        actor=actor,
    )


def notify_invoice_issued(invoice, actor=None):
    return queue_sms(
        phone=_client_phone(invoice.client),
        body=templates.invoice_issued(invoice),
        purpose=SmsPurpose.INVOICE_ISSUED,
        client=invoice.client,
        entity="finance.Invoice",
        entity_id=invoice.pk,
        actor=actor,
    )


def notify_invoice_reminder(invoice, actor=None):
    return queue_sms(
        phone=_client_phone(invoice.client),
        body=templates.invoice_reminder(invoice),
        purpose=SmsPurpose.INVOICE_REMINDER,
        client=invoice.client,
        entity="finance.Invoice",
        entity_id=invoice.pk,
        actor=actor,
    )


__all__ = [
    "deliver",
    "latest_for",
    "notify_invoice_issued",
    "notify_invoice_reminder",
    "notify_payment_receipt",
    "notify_payment_received",
    "queue_sms",
    "retry_pending",
]
