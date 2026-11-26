"""notifications/services/notification_service.py"""
from __future__ import annotations
from django.db import transaction
from django.utils import timezone
from notifications.models import Notification
from notifications.constants import NotificationPriority


@transaction.atomic
def notify_user(*, recipient, category, title, body="", actor=None, priority=NotificationPriority.NORMAL, entity="", entity_id="", extra=None):
    return Notification.objects.create(
        recipient=recipient,
        actor=actor,
        category=category,
        priority=priority,
        title=title,
        body=body,
        entity=entity,
        entity_id=str(entity_id) if entity_id else "",
        extra=extra or {},
    )


@transaction.atomic
def mark_read(*, notification_id, recipient):
    notif = Notification.objects.filter(pk=notification_id, recipient=recipient).first()
    if notif:
        notif.mark_read()
    return notif


@transaction.atomic
def mark_all_read(*, recipient):
    return (
        Notification.objects
        .for_recipient(recipient.pk)
        .unread()
        .update(is_read=True, read_at=timezone.now())
    )