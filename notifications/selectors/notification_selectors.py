"""notifications/selectors/notification_selectors.py — read helpers."""
from notifications.models import Notification


def list_notifications(*, recipient_id, filters=None):
    qs = (
        Notification.objects
        .for_recipient(recipient_id)
        .select_related("actor")
    )
    if not filters:
        return qs
    if filters.get("unread") in ("true", "True", True):
        qs = qs.unread()
    if category := filters.get("category"):
        qs = qs.of_category(category)
    return qs


def unread_count(*, recipient_id):
    return Notification.objects.for_recipient(recipient_id).unread().count()