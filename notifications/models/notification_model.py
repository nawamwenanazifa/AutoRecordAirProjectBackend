"""
notifications/models/notification_model.py
===========================================
In-app notifications (§8 "Notifications System", Requisition §7).

``message`` holds the text and ``link`` the frontend route to open.
``category``/``priority``/``entity`` let the UI group and filter them.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone

from notifications.constants import NotificationCategory, NotificationPriority
from notifications.managers import NotificationManager


class Notification(models.Model):
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="notifications",
        on_delete=models.CASCADE,
        db_index=True,
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="+",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    category = models.CharField(
        max_length=40,
        choices=NotificationCategory.choices,
        default=NotificationCategory.SYSTEM,
        db_index=True,
    )
    priority = models.CharField(
        max_length=10,
        choices=NotificationPriority.choices,
        default=NotificationPriority.NORMAL,
    )
    title = models.CharField(max_length=255)
    message = models.TextField(blank=True, default="")
    link = models.CharField(max_length=255, blank=True, default="")
    entity = models.CharField(max_length=100, blank=True, default="")
    entity_id = models.CharField(max_length=64, blank=True, default="")
    extra = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(
        default=timezone.now, db_index=True, editable=False,
    )

    objects = NotificationManager()

    class Meta:
        db_table = "notifications_notification"
        ordering = ["-created_at"]
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"

    def __str__(self):
        return f"{self.title} → {self.recipient}"

    @property
    def body(self):
        """Older name for ``message``, still read by some screens."""
        return self.message

    def mark_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=["is_read", "read_at"])


__all__ = ["Notification"]
