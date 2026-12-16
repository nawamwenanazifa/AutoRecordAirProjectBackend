"""sms/models.py — one row per text message to a client."""
from django.db import models

from core.models import BaseModel
from sms.constants import SmsPurpose, SmsStatus


class SmsMessage(BaseModel):
    client = models.ForeignKey(
        "clients.Client", related_name="sms_messages",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    to = models.CharField(max_length=20, blank=True, default="",
                          help_text="Number in international form, e.g. +256772000000.")
    body = models.TextField()
    purpose = models.CharField(max_length=20, choices=SmsPurpose.choices, db_index=True)

    # What the message is about, e.g. ("finance.Payment", <uuid>).
    entity = models.CharField(max_length=64, blank=True, default="", db_index=True)
    entity_id = models.CharField(max_length=64, blank=True, default="", db_index=True)

    status = models.CharField(max_length=10, choices=SmsStatus.choices,
                              default=SmsStatus.QUEUED, db_index=True)
    provider = models.CharField(max_length=40, blank=True, default="")
    provider_message_id = models.CharField(max_length=100, blank=True, default="")
    error = models.TextField(blank=True, default="")
    attempts = models.PositiveSmallIntegerField(default=0)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "SMS message"
        verbose_name_plural = "SMS messages"
        indexes = [models.Index(fields=["entity", "entity_id", "-created_at"])]

    def __str__(self):
        return f"SMS to {self.to or '?'} ({self.get_purpose_display()}, {self.status})"
