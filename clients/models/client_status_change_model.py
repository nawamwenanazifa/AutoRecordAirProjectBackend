"""clients/models/client_status_change_model.py - every Active/
Suspended/Blacklisted transition, with who and why. Feeds spec section
11 (Audit Readiness)."""
from django.conf import settings
from django.db import models

from clients.constants import ClientStatus
from clients.models.client_model import Client
from core.models import BaseModel


class ClientStatusChange(BaseModel):
    client = models.ForeignKey(Client, related_name="status_history", on_delete=models.CASCADE)
    previous_status = models.CharField(max_length=15, choices=ClientStatus.choices)
    new_status = models.CharField(max_length=15, choices=ClientStatus.choices)
    reason = models.TextField(blank=True)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta(BaseModel.Meta):
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.client}: {self.previous_status} -> {self.new_status}"