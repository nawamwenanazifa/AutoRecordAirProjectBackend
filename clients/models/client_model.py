"""
clients/models/client_model.py
==============================

Spec section 2.A, Client Management Module.

An advertiser, sponsor, or program client — individual or company.
"""
from django.db import models

from clients.constants import ClientStatus, ClientType
from clients.managers.client_manager import ClientManager
from core.models import BaseModel
from core.services.identifiers import generate_reference_number
from core.models.contact_fields import ContactEmailField, PhoneNumberField
from core.validators.contacts import validate_mobile_number


class Client(BaseModel):
    client_code = models.CharField(max_length=20, unique=True, editable=False)
    client_type = models.CharField(
        max_length=10,
        choices=ClientType.choices,
        default=ClientType.INDIVIDUAL,
    )

    # NEW: Link an individual to a parent company
    parent_company = models.ForeignKey(
        "self",
        related_name="individual_clients",
        null=True, blank=True,
        on_delete=models.SET_NULL,
        limit_choices_to={'client_type': 'company'},
        help_text="The company this individual belongs to (if any)."
    )

    # Individual fields
    first_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100, blank=True)

    # Company fields
    company_name = models.CharField(max_length=150, blank=True)
    contact_person = models.CharField(
        max_length=150, blank=True,
        help_text="Primary contact at the company.",
    )

    email = ContactEmailField(blank=True)
    # Receipts and invoice messages are texted here, so it must be a mobile.
    phone_number = PhoneNumberField(
        validators=[validate_mobile_number],
        help_text="Mobile number for SMS receipts, e.g. +256772123456.",
    )
    address = models.TextField(blank=True)

    status = models.CharField(
        max_length=15,
        choices=ClientStatus.choices,
        default=ClientStatus.ACTIVE,
        db_index=True,
    )
    
    # --- Prepaid vs Postpaid ---
    client_category = models.CharField(
        max_length=20,
        choices=[("prepaid", "Prepaid (Credit)"), ("postpaid", "Postpaid (Invoice)")],
        default="postpaid",
        help_text="Prepaid: Pays upfront. Postpaid: Consumes then invoiced."
    )

    notes = models.TextField(blank=True)

    is_station = models.BooleanField(
        default=False, editable=False,
        help_text="The station itself, used to schedule its own programs. Hidden from client lists.",
    )

    objects = ClientManager()

    class Meta(BaseModel.Meta):
        indexes = [models.Index(fields=["status"])]
        constraints = [
            models.UniqueConstraint(
                fields=["is_station"], condition=models.Q(is_station=True), name="one_station_client",
            ),
        ]

    def __str__(self):
        return self.display_name

    @property
    def display_name(self):
        if self.client_type == ClientType.COMPANY:
            return self.company_name or self.client_code
        return f"{self.first_name} {self.last_name}".strip() or self.client_code

    def save(self, *args, **kwargs):
        if not self.client_code:
            self.client_code = generate_reference_number(
                "CLI", type(self), field="client_code",
            )
        super().save(*args, **kwargs)