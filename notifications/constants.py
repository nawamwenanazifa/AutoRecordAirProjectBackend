"""
notifications/constants.py
==========================

Notification categories. The category drives the icon and grouping in
the UI, and lets a user mute whole classes of notifications if that
becomes a feature request.
"""
from django.db import models


class NotificationCategory(models.TextChoices):
    # Requisition workflow (§7 of the Requisition spec)
    REQUISITION_SUBMITTED = "requisition.submitted", "Requisition submitted"
    REQUISITION_FORWARDED = "requisition.forwarded", "Requisition forwarded"
    REQUISITION_APPROVED = "requisition.approved", "Requisition approved"
    REQUISITION_DECLINED = "requisition.declined", "Requisition declined"
    REQUISITION_AUTHORIZED = "requisition.authorized", "Requisition authorized"
    REQUISITION_PAYMENT = "requisition.payment", "Requisition payment"
    REQUISITION_CLOSED = "requisition.closed", "Requisition closed"

    # Reserved for future modules
    SYSTEM = "system", "System"
    ANNOUNCEMENT = "announcement", "Announcement"


class NotificationPriority(models.TextChoices):
    LOW = "low", "Low"
    NORMAL = "normal", "Normal"
    HIGH = "high", "High"
    URGENT = "urgent", "Urgent"


__all__ = ["NotificationCategory", "NotificationPriority"]