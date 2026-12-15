"""notifications/services/notification_service.py

Create notifications in-system and, when the recipient has an email
address and email is configured, by email too (§8, Requisition §7).
Emails are sent after the surrounding transaction commits, so a rolled
back action never emails anyone, and a mail failure never breaks it.
"""
from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from notifications.constants import NotificationCategory, NotificationPriority
from notifications.models import Notification

logger = logging.getLogger("notifications")


def _send_email(recipient, title, message, link):
    if not getattr(settings, "NOTIFICATIONS_EMAIL_ENABLED", False):
        return
    address = getattr(recipient, "email", "")
    if not address:
        return
    base = getattr(settings, "FRONTEND_URL", "").rstrip("/")
    body = message + (f"\n\nOpen: {base}{link}" if base and link else "")

    def _go():
        try:
            send_mail(
                subject=f"[{settings.STATION_NAME}] {title}",
                message=body,
                from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
                recipient_list=[address],
                fail_silently=False,
            )
        except Exception:  # noqa: BLE001
            logger.exception("Notification email to %s failed", address)

    transaction.on_commit(_go)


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
    body=None,
):
    if body and not message:
        message = body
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
    if email:
        _send_email(recipient, title, message, link)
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
