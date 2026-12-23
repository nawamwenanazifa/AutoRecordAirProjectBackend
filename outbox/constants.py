"""outbox/constants.py — channels, purposes and states of a message."""
from django.db import models


class Channel(models.TextChoices):
    EMAIL = "email", "Email"
    SMS = "sms", "SMS"


class Purpose(models.TextChoices):
    # To clients
    PAYMENT_RECEIVED = "payment_received", "Payment received"
    PAYMENT_RECEIPT = "payment_receipt", "Official receipt"
    INVOICE_ISSUED = "invoice_issued", "Invoice issued"
    INVOICE_REMINDER = "invoice_reminder", "Invoice reminder"
    ACCESS_CODE = "access_code", "Sign-in code"
    # To staff
    NOTIFICATION = "notification", "Staff notification"
    OTHER = "other", "Other"


class Status(models.TextChoices):
    QUEUED = "queued", "Sending"
    SENT = "sent", "Sent"
    FAILED = "failed", "Failed"
    SKIPPED = "skipped", "Not sent"  # channel off, or no usable address/number


__all__ = ["Channel", "Purpose", "Status"]
