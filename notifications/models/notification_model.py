"""
notifications/models/notification_model.py
==========================================

In-app notifications (§7 of the Requisition spec).

Design
------
Plain models.Model (not BaseModel) with a BigAutoField pk. Notifications
are high-volume and don't need UUID pks (never addressed by URL) or
soft-delete (a "read" notification is marked as such, not deleted).
The related-object reference is stored as a string pair
(entity + entity_id) so this table can attach to anything — a
requisition today, a leave request later.

If a notification is "hard" deleted (e.g. by a cleanup job), the
audit trail of that event lives elsewhere — this table is not part of
the audit trail, it's a user-facing inbox.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone

from notifications.constants import NotificationCategory, NotificationPriority
from notifications.managers.notification_manager import NotificationManager


class Notification(models.Model):
    # --- Who gets it --------------------------------------------------------
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="notifications",
        on_delete=models.CASCADE,
        db_index=True,
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="notifications_triggered",
        null=True, blank=True,
        on_delete=models.SET_NULL,
        help_text="Who triggered the event. Null for system-generated.",
    )

    # --- What it's about ---------------------------------------------------
    category = models.CharField(
        max_length=40,
        choices=NotificationCategory.choices,
        db_index=True,
    )
    priority = models.CharField(
        max_length=10,
        choices=NotificationPriority.choices,
        default=NotificationPriority.NORMAL,
    )
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True, default="")

    # --- What it points at -------------------------------------------------
    # Generic reference so notifications aren't tied to one model. The
    # UI uses these to build a link: /requisitions/{entity_id}/.
    entity = models.CharField(max_length=100, blank=True, default="")
    entity_id = models.CharField(max_length=64, blank=True, default="")

    # --- State -------------------------------------------------------------
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    # --- Extra payload -----------------------------------------------------
    extra = models.JSONField(default=dict, blank=True)

    # --- When --------------------------------------------------------------
    created_at = models.DateTimeField(
        default=timezone.now, db_index=True, editable=False,
    )

    # --- Manager -----------------------------------------------------------
    # Chained from NotificationQuerySet so .for_recipient(), .unread(),
    # .of_category() are all available directly on Notification.objects.
    objects = NotificationManager()

    class Meta:
        db_table = "notifications_notification"
        ordering = ["-created_at"]
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"
        indexes = [
            models.Index(fields=["recipient", "is_read", "-created_at"]),
            models.Index(fields=["entity", "entity_id"]),
        ]

    def __str__(self):
        return f"[{self.category}] {self.title} → {self.recipient}"

    def mark_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=["is_read", "read_at"])


__all__ = ["Notification"]