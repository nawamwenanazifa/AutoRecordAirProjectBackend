"""sms/constants.py — what a message is for and where it is."""
from django.db import models


class SmsPurpose(models.TextChoices):
    PAYMENT_RECEIVED = "payment_received", "Payment received"
    PAYMENT_RECEIPT = "payment_receipt", "Official receipt"
    INVOICE_ISSUED = "invoice_issued", "Invoice issued"
    INVOICE_REMINDER = "invoice_reminder", "Invoice reminder"


class SmsStatus(models.TextChoices):
    QUEUED = "queued", "Queued"
    SENT = "sent", "Sent"
    FAILED = "failed", "Failed"
    SKIPPED = "skipped", "Not sent"  # SMS off, or no usable phone number


# Sends retried by ``send_pending_sms`` stop after this many attempts.
MAX_ATTEMPTS = 3

__all__ = ["MAX_ATTEMPTS", "SmsPurpose", "SmsStatus"]
