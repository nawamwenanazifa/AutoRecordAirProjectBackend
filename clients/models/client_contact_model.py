"""clients/models/client_contact_model.py - additional contact people
for a client. A company client can have several; only one is primary."""
from django.db import models

from clients.models.client_model import Client
from core.models import BaseModel
from core.validators.fields import phone_number_validator


class ClientContact(BaseModel):
    client = models.ForeignKey(Client, related_name="contacts", on_delete=models.CASCADE)
    name = models.CharField(max_length=150)
    title = models.CharField(max_length=100, blank=True)
    phone_number = models.CharField(max_length=20, blank=True, validators=[phone_number_validator])
    email = models.EmailField(blank=True)
    is_primary = models.BooleanField(default=False)

    class Meta(BaseModel.Meta):
        constraints = [
            models.UniqueConstraint(
                fields=["client"],
                condition=models.Q(is_primary=True, is_deleted=False),
                name="unique_primary_contact_per_client",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.client})"