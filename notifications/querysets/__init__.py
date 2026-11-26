"""notifications/querysets/__init__.py — re-exports."""
from notifications.querysets.notification_qs import NotificationQuerySet  # noqa: F401

__all__ = ["NotificationQuerySet"]