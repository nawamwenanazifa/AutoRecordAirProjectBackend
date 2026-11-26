from django.db import models
from django.conf import settings

from core.models import BaseModel


class BroadcastLog(BaseModel):
    program_name = models.CharField(max_length=150, db_index=True)
    air_date = models.DateTimeField(db_index=True)
    duration_seconds = models.PositiveIntegerField()
    log_details = models.JSONField(
        default=dict,
        help_text="Raw payload received from Jazlah Soho.",
    )

    class Meta:
        ordering = ["-air_date"]
        verbose_name = "Broadcast Log"
        verbose_name_plural = "Broadcast Logs"
        indexes = [
            models.Index(fields=["-air_date"], name="broadcast_air_date_idx"),
        ]

    def __str__(self):
        return f"{self.program_name} @ {self.air_date:%Y-%m-%d %H:%M}"


class StaffActivityLog(BaseModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.SET_NULL, 
        null=True,
        help_text="The staff member who performed the action."
    )
    action = models.CharField(
        max_length=255, 
        db_index=True,
        help_text="A short description of the action, e.g., 'Confirmed Payment'."
    )
    details = models.TextField(
        blank=True, 
        default="",
        help_text="Extra context, e.g., 'Payment ID: 123'."
    )
    ip_address = models.GenericIPAddressField(
        null=True, 
        blank=True,
        help_text="The IP address of the user."
    )

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Staff Activity Log"
        verbose_name_plural = "Staff Activity Logs"

    def __str__(self):
        return f"{self.user} - {self.action} @ {self.created_at}"