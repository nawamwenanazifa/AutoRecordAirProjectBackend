"""notifications/services/notification_service.py

Create notifications in-system and, at the same moment, by email and SMS
(§8, Requisition §7):

- email, when the recipient has an address (``NOTIFICATIONS_EMAIL_ENABLED``)
- SMS to the recipient's mobile, for notifications of at least
  ``NOTIFICATIONS_SMS_MIN_PRIORITY`` (``NOTIFICATIONS_SMS_ENABLED``)

Both go through the outbox: they are sent straight after the surrounding
transaction commits, so a rolled back action never messages anyone, a
provider failure never breaks it, and failed sends are retried.
"""
from __future__ import annotations

import logging

from django.conf import settings
from django.utils import timezone

from notifications.constants import NotificationCategory, NotificationPriority
from notifications.models import Notification

logger = logging.getLogger("notifications")

_PRIORITY_ORDER = [
    NotificationPriority.LOW, NotificationPriority.NORMAL,
    NotificationPriority.HIGH, NotificationPriority.URGENT,
]


def _rank(priority):
    try:
        return _PRIORITY_ORDER.index(priority)
    except ValueError:
        return 1


def _link_url(link):
    base = getattr(settings, "FRONTEND_URL", "").rstrip("/")
    return f"{base}{link}" if base and link else ""


def _send_email(notif, recipient):
    if not getattr(settings, "NOTIFICATIONS_EMAIL_ENABLED", True):
        return None
    address = getattr(recipient, "email", "")
    if not address:
        return None
    from outbox.constants import Purpose
    from outbox.services import queue_email

    url = _link_url(notif.link)
    name = recipient.get_full_name() or recipient.username
    body = f"Hello {name},\n\n{notif.message or notif.title}\n"
    if url:
        body += f"\nOpen: {url}\n"
    body += f"\n{settings.STATION_NAME}\n"
    return queue_email(
        address=address, subject=f"[{settings.STATION_NAME}] {notif.title}", body=body,
        purpose=Purpose.NOTIFICATION, user=recipient,
        entity="notifications.Notification", entity_id=notif.pk, actor=notif.actor,
    )


def _send_sms(notif, recipient):
    if not getattr(settings, "NOTIFICATIONS_SMS_ENABLED", True):
        return None
    minimum = getattr(settings, "NOTIFICATIONS_SMS_MIN_PRIORITY", NotificationPriority.NORMAL)
    if _rank(notif.priority) < _rank(minimum):
        return None
    phone = getattr(recipient, "phone_number", "")
    if not phone:
        return None
    from outbox.constants import Purpose
    from outbox.services import queue_sms

    station = getattr(settings, "SMS_STATION_NAME", "") or settings.STATION_NAME
    text = f"{station}: {notif.title}."
    if notif.message:
        text += f" {notif.message}"
    return queue_sms(
        phone=phone, body=text[:459], purpose=Purpose.NOTIFICATION, user=recipient,
        entity="notifications.Notification", entity_id=notif.pk, actor=notif.actor,
    )


def notify_user(
    *,
    recipient,
    title,
    message="",
    link="",
    category=NotificationCategory.SYSTEM,
    actor=None,
    priority=NotificationPriority.NORMAL,
    entity="",
    entity_id="",
    extra=None,
    email=True,
    sms=None,
    body=None,
):
    """Notify one staff member in the app, by email and by SMS.

    ``email=False`` keeps it in the app only. ``sms`` follows ``email``
    unless given.
    """
    if body and not message:
        message = body
    if sms is None:
        sms = email
    notif = Notification.objects.create(
        recipient=recipient,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        category=category,
        priority=priority,
        title=title[:255],
        message=message,
        link=link[:255],
        entity=entity,
        entity_id=str(entity_id) if entity_id else "",
        extra=extra or {},
    )
    if not getattr(recipient, "is_active", True):
        return notif
    if email:
        _send_email(notif, recipient)
    if sms:
        _send_sms(notif, recipient)
    return notif


def notify_role(role_slugs, *, exclude=None, **kwargs):
    """Notify every active user holding one of ``role_slugs``."""
    from accounts.models import User

    if isinstance(role_slugs, str):
        role_slugs = [role_slugs]
    users = User.objects.filter(role__name__in=list(role_slugs), is_active=True)
    if exclude is not None:
        users = users.exclude(pk=getattr(exclude, "pk", exclude))
    return [notify_user(recipient=u, **kwargs) for u in users]


def mark_read(*, notification_id, recipient):
    notif = Notification.objects.filter(pk=notification_id, recipient=recipient).first()
    if notif:
        notif.mark_read()
    return notif


def mark_all_read(*, recipient):
    return (
        Notification.objects
        .for_recipient(recipient.pk)
        .unread()
        .update(is_read=True, read_at=timezone.now())
    )
