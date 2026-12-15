"""notifications/selectors/notification_selectors.py - read helpers.

The Notification model is a simple model (recipient, title, message, link,
is_read, created_at). It has no custom manager methods, no "actor" and no
"category", so these helpers filter on the real fields directly.
"""
from notifications.models import Notification


def list_notifications(*, recipient_id, filters=None):
    """Notifications for one user, newest first (Meta.ordering)."""
    qs = Notification.objects.filter(recipient_id=recipient_id)
    if not filters:
        return qs
    if filters.get("unread") in ("true", "True", True):
        qs = qs.filter(is_read=False)
    return qs


def unread_count(*, recipient_id):
    return Notification.objects.filter(
        recipient_id=recipient_id, is_read=False
    ).count()