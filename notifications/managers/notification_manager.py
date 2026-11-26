"""notifications/managers/notification_manager.py"""
from django.db import models

from notifications.querysets.notification_qs import NotificationQuerySet


class NotificationManager(models.Manager.from_queryset(NotificationQuerySet)):
    """Standard manager. No soft-delete — this model has no is_deleted."""