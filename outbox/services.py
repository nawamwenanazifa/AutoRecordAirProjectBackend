"""outbox/services.py — queue and deliver email and SMS.

``queue_email`` / ``queue_sms`` store the message, then deliver it as
soon as the surrounding database transaction commits, so a rolled-back
action never messages anyone. Delivery runs on a short background
thread, so the person clicking the button is not kept waiting for the
mail server or SMS provider. A failed send is tried again once straight
away, then by ``python manage.py send_pending_messages`` (cron, every
minute or two) with growing gaps, up to ``OUTBOX_MAX_ATTEMPTS`` times.

``OUTBOX_SEND_IN_BACKGROUND=False`` sends inline (tests, debugging).
"""
from __future__ import annotations

import logging
import threading
import time
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMessage, get_connection
from django.db import close_old_connections, transaction
from django.db.models import F, Q
from django.utils import timezone

from core.validators.contacts import is_mobile, normalize_email, normalize_phone
from outbox.constants import Channel, Purpose, Status
from outbox.models import OutboundMessage
from outbox.sms_backends import SendResult, get_backend

logger = logging.getLogger("outbox")


def _setting(name, default):
    return getattr(settings, name, default)


def max_attempts():
    return int(_setting("OUTBOX_MAX_ATTEMPTS", 5))


def sms_enabled():
    return bool(_setting("SMS_ENABLED", True))


def email_enabled():
    return bool(_setting("EMAIL_ENABLED", True))


def _mail_connection():
    timeout = int(_setting("OUTBOX_EMAIL_TIMEOUT", 20) or 20)
    connection = get_connection(fail_silently=False)
    if hasattr(connection, "timeout") and connection.timeout is None:
        connection.timeout = timeout
    return connection


def _mail_backend_name(connection):
    return type(connection).__module__.rsplit(".", 1)[-1]  # smtp, console, locmem...


def email_configured():
    """False when the SMTP mail backend has no server to talk to."""
    try:
        connection = get_connection(fail_silently=True)
    except Exception:  # noqa: BLE001
        return False
    if _mail_backend_name(connection) == "smtp" and not getattr(connection, "host", ""):
        return False
    return True


def sms_backend_delivers():
    try:
        return bool(getattr(get_backend(), "delivers", True))
    except Exception:  # noqa: BLE001
        return False


# =============================================================================
# DELIVERY
# =============================================================================

def _send_email(msg):
    connection = _mail_connection()
    email = EmailMessage(
        subject=msg.subject,
        body=msg.body,
        from_email=_setting("DEFAULT_FROM_EMAIL", None),
        to=[msg.to],
        connection=connection,
    )
    email.send(fail_silently=False)
    return SendResult(ok=True), _mail_backend_name(connection)


def _send_sms(msg):
    backend = get_backend()
    return backend.send(msg.to, msg.body), getattr(backend, "name", "")


def deliver(message_id):
    """Send one queued or failed message now. Returns the row.

    Safe to call twice at once (thread and cron): the attempt is claimed
    with a conditional update, so only one of them sends.
    """
    msg = OutboundMessage.objects.filter(pk=message_id).first()
    if msg is None or msg.status not in (Status.QUEUED, Status.FAILED):
        return msg
    if msg.attempts >= max_attempts():
        return msg
    now = timezone.now()
    claimed = OutboundMessage.objects.filter(
        pk=msg.pk, attempts=msg.attempts, status__in=[Status.QUEUED, Status.FAILED],
    ).update(attempts=F("attempts") + 1, last_attempt_at=now)
    if not claimed:
        return OutboundMessage.objects.filter(pk=message_id).first()
    msg.refresh_from_db()

    provider = ""
    try:
        if msg.channel == Channel.EMAIL:
            result, provider = _send_email(msg)
        else:
            result, provider = _send_sms(msg)
    except Exception as exc:  # noqa: BLE001 — a provider bug must not escape
        logger.exception("Sending %s %s failed", msg.channel, msg.pk)
        result = SendResult(ok=False, error=f"{type(exc).__name__}: {exc}")

    return _record_result(msg, result, provider)


def _record_result(msg, result, provider):
    msg.provider = (provider or "")[:40]
    if result.ok:
        msg.status = Status.SENT
        msg.provider_message_id = (result.message_id or "")[:120]
        msg.cost = (result.cost or "")[:40]
        msg.sent_at = timezone.now()
        msg.error = ""
    else:
        msg.status = Status.FAILED
        msg.error = (result.error or "Unknown error")[:1000]
        logger.warning("%s %s to %s failed: %s", msg.channel, msg.pk, msg.to, msg.error)
    msg.save(update_fields=[
        "provider", "status", "provider_message_id", "cost", "sent_at", "error", "updated_at",
    ])
    return msg


def _deliver_now_with_retry(message_id):
    msg = deliver(message_id)
    retries = int(_setting("OUTBOX_INSTANT_RETRIES", 1))
    while msg is not None and msg.status == Status.FAILED and retries > 0:
        time.sleep(float(_setting("OUTBOX_INSTANT_RETRY_DELAY", 5)))
        retries -= 1
        msg = deliver(message_id)
    return msg


def _deliver_in_thread(message_id):
    def run():
        try:
            _deliver_now_with_retry(message_id)
        except Exception:  # noqa: BLE001
            logger.exception("Background delivery of %s crashed", message_id)
        finally:
            close_old_connections()

    threading.Thread(target=run, name=f"outbox-{message_id}", daemon=True).start()


def _schedule(message_id):
    if _setting("OUTBOX_SEND_IN_BACKGROUND", True):
        transaction.on_commit(lambda: _deliver_in_thread(message_id))
    else:
        transaction.on_commit(lambda: _deliver_now_with_retry(message_id))


def _backoff(attempts):
    """Minutes to wait after ``attempts`` tries: 1, 2, 5, 15, 30, 60..."""
    steps = [1, 2, 5, 15, 30, 60]
    return steps[min(max(attempts - 1, 0), len(steps) - 1)]


def retry_pending(limit=200):
    """Send messages that are still waiting or failed and have tries left.

    Called by ``send_pending_messages``. A queued message is left alone
    for its first two minutes, while its background send is in flight.
    """
    now = timezone.now()
    candidates = (
        OutboundMessage.objects
        .filter(status__in=[Status.QUEUED, Status.FAILED], attempts__lt=max_attempts())
        .filter(Q(status=Status.FAILED) | Q(created_at__lte=now - timedelta(minutes=2)))
        .exclude(purpose=Purpose.ACCESS_CODE)  # only a masked copy is stored
        .order_by("created_at")[:limit]
    )
    sent = []
    for msg in candidates:
        if msg.last_attempt_at and msg.last_attempt_at > now - timedelta(minutes=_backoff(msg.attempts)):
            continue
        sent.append(deliver(msg.pk))
    return sent


def resend(message, actor=None):
    """Send a copy of ``message`` again (staff pressed "Send again")."""
    common = dict(
        body=message.body, purpose=message.purpose, client=message.client, user=message.recipient_user,
        entity=message.entity, entity_id=message.entity_id, actor=actor,
    )
    if message.channel == Channel.SMS:
        return queue_sms(phone=message.to, **common)
    return queue_email(address=message.to, subject=message.subject, **common)


# =============================================================================
# QUEUEING
# =============================================================================

def _queue(*, channel, to, body, purpose, subject="", client=None, user=None,
           entity="", entity_id="", actor=None, skip_reason=""):
    msg = OutboundMessage.objects.create(
        channel=channel,
        purpose=purpose,
        client=client,
        recipient_user=user,
        to=to or "",
        subject=(subject or "")[:255],
        body=body,
        entity=entity,
        entity_id=str(entity_id) if entity_id else "",
        status=Status.SKIPPED if skip_reason else Status.QUEUED,
        error=skip_reason,
        created_by=actor if getattr(actor, "is_authenticated", False) else None,
    )
    if not skip_reason:
        _schedule(msg.pk)
    return msg


def queue_sms(*, phone, body, purpose=Purpose.OTHER, client=None, user=None,
              entity="", entity_id="", actor=None):
    """Store a text message and send it once the transaction commits.

    A message that cannot be sent (SMS off, or no mobile number) is still
    stored, as "Not sent" with the reason, so staff can see why.
    """
    to = normalize_phone(phone)
    reason = ""
    if not sms_enabled():
        reason = "SMS is turned off (SMS_ENABLED=False)."
    elif not to:
        reason = f"No valid phone number ({phone or 'none'})."
    elif not is_mobile(to):
        reason = f"{to} is a landline and cannot receive SMS."
    return _queue(
        channel=Channel.SMS, to=to, body=body, purpose=purpose, client=client,
        user=user, entity=entity, entity_id=entity_id, actor=actor, skip_reason=reason,
    )


def send_secret_sms(*, phone, body, shown_body, purpose, client=None):
    """Text a one-time code. Only ``shown_body`` is stored, so staff who read
    sent messages cannot use it. That also means one try: a code that did not
    arrive is asked for again, not sent late."""
    to = normalize_phone(phone)
    reason = "" if sms_enabled() else "SMS is turned off (SMS_ENABLED=False)."
    msg = OutboundMessage.objects.create(
        channel=Channel.SMS, purpose=purpose, client=client, to=to, body=shown_body,
        status=Status.SKIPPED if reason else Status.QUEUED, error=reason, attempts=1,
    )

    def send():
        try:
            backend = get_backend()
            result, provider = backend.send(to, body), getattr(backend, "name", "")
        except Exception as exc:  # noqa: BLE001 - a provider bug must not escape
            logger.exception("Sending code %s failed", msg.pk)
            result, provider = SendResult(ok=False, error=f"{type(exc).__name__}: {exc}"), ""
        _record_result(msg, result, provider)

    def run():
        try:
            send()
        finally:
            close_old_connections()

    if not reason:
        if _setting("OUTBOX_SEND_IN_BACKGROUND", True):
            transaction.on_commit(lambda: threading.Thread(target=run, daemon=True).start())
        else:
            transaction.on_commit(send)
    return msg


def queue_email(*, address, subject, body, purpose=Purpose.OTHER, client=None, user=None,
                entity="", entity_id="", actor=None):
    """Store an email and send it once the transaction commits."""
    to = normalize_email(address) or ""
    reason = ""
    if not email_enabled():
        reason = "Email is turned off (EMAIL_ENABLED=False)."
    elif not to:
        reason = "No email address."
    elif not email_configured():
        reason = "Email is not set up on the server (EMAIL_HOST is empty)."
    return _queue(
        channel=Channel.EMAIL, to=to, subject=subject, body=body, purpose=purpose,
        client=client, user=user, entity=entity, entity_id=entity_id, actor=actor, skip_reason=reason,
    )


def latest_for(entity, entity_id, channel=None):
    qs = OutboundMessage.objects.filter(entity=entity, entity_id=str(entity_id))
    if channel:
        qs = qs.filter(channel=channel)
    return qs.order_by("-created_at").first()


__all__ = [
    "deliver",
    "email_configured",
    "latest_for",
    "queue_email",
    "queue_sms",
    "resend",
    "retry_pending",
    "send_secret_sms",
    "sms_backend_delivers",
]
