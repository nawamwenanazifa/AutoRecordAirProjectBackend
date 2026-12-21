"""outbox/models.py — one row per email or SMS the system sends."""
from django.conf import settings
from django.db import models

from core.models import BaseModel
from outbox.constants import Channel, Purpose, Status


class OutboundMessage(BaseModel):
    channel = models.CharField(max_length=5, choices=Channel.choices, db_index=True)
    purpose = models.CharField(max_length=20, choices=Purpose.choices, db_index=True)

    # Who it is for: a client, a staff member, or just an address.
    client = models.ForeignKey(
        "clients.Client", related_name="outbound_messages",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    recipient_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="outbound_messages",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    to = models.CharField(
        max_length=254, blank=True, default="",
        help_text="Email address, or phone number in international form (+256772000000).",
    )
    subject = models.CharField(max_length=255, blank=True, default="")
    body = models.TextField()

    # What the message is about, e.g. ("finance.Payment", <uuid>).
    entity = models.CharField(max_length=64, blank=True, default="", db_index=True)
    entity_id = models.CharField(max_length=64, blank=True, default="", db_index=True)

    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED, db_index=True)
    provider = models.CharField(max_length=40, blank=True, default="")
    provider_message_id = models.CharField(max_length=120, blank=True, default="")
    cost = models.CharField(max_length=40, blank=True, default="", help_text="As reported by the SMS provider.")
    error = models.TextField(blank=True, default="")
    attempts = models.PositiveSmallIntegerField(default=0)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta(BaseModel.Meta):
        ordering = ["-created_at"]
        verbose_name = "outgoing message"
        indexes = [
            models.Index(fields=["entity", "entity_id", "-created_at"]),
            models.Index(fields=["status", "channel"]),
        ]

    def __str__(self):
        return f"{self.get_channel_display()} to {self.to or '?'} ({self.get_purpose_display()}, {self.status})"
