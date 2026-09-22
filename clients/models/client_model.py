"""clients/models/client_model.py - spec section 2.A, Client
Management Module. An advertiser, sponsor, or program client -
individual or company."""
from django.db import models

from clients.constants import ClientStatus, ClientType
from clients.managers.client_manager import ClientManager
from core.models import BaseModel
from core.services.identifiers import generate_reference_number
from core.validators.fields import phone_number_validator


class Client(BaseModel):
    client_code = models.CharField(max_length=20, unique=True, editable=False)
    client_type = models.CharField(max_length=10, choices=ClientType.choices, default=ClientType.INDIVIDUAL)

    first_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100, blank=True)

    company_name = models.CharField(max_length=150, blank=True)
    contact_person = models.CharField(max_length=150, blank=True, help_text="Primary contact at the company.")

    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=20, validators=[phone_number_validator])
    address = models.TextField(blank=True)

    status = models.CharField(max_length=15, choices=ClientStatus.choices, default=ClientStatus.ACTIVE, db_index=True)
    notes = models.TextField(blank=True)

    objects = ClientManager()

    class Meta(BaseModel.Meta):
        indexes = [models.Index(fields=["status"])]

    def __str__(self):
        return self.display_name

    @property
    def display_name(self):
        if self.client_type == ClientType.COMPANY:
            return self.company_name or self.client_code
        return f"{self.first_name} {self.last_name}".strip() or self.client_code

    def save(self, *args, **kwargs):
        if not self.client_code:
            count_this_year = Client.all_objects.filter(created_at__year=self._current_year()).count() + 1
            self.client_code = generate_reference_number("CLI", count_this_year)
        super().save(*args, **kwargs)

    @staticmethod
    def _current_year():
        from django.utils import timezone
        return timezone.now().year