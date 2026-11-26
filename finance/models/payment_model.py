"""
finance/models/payment_model.py — §2.C 'Payment confirmation workflow'.

A payment records money received against an invoice. It starts
unconfirmed; Finance confirms it, which generates a receipt and
updates the invoice's status.

Payment method comes from core.constants.choices.PaymentMethod — cash,
bank transfer, mobile money, cheque (§2.C).
"""
from django.conf import settings
from django.db import models

from core.constants.choices import PaymentMethod
from core.models import BaseModel
from finance.managers.payment_manager import (
    ActivePaymentManager,
    AllPaymentManager,
)
from finance.models.invoice_model import Invoice


class Payment(BaseModel):
    # --- Identity -----------------------------------------------------------
    invoice = models.ForeignKey(
        Invoice, related_name="payments", on_delete=models.PROTECT,
    )

    # --- Money --------------------------------------------------------------
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default="UGX")
    method = models.CharField(
        max_length=20, choices=PaymentMethod.choices, db_index=True,
    )

    # --- Bank/instrument reference ------------------------------------------
    reference_number = models.CharField(
        max_length=64, blank=True, default="",
        help_text="Bank transfer ref, cheque number, mobile money txn ID.",
    )
    received_at = models.DateTimeField(
        db_index=True,
        help_text="When the money was physically received.",
    )

    # --- Recording & confirmation ------------------------------------------
    # recording is who logged the payment; confirmation is Finance
    # signing off. Separation of duties: different users.
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="payments_recorded",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="payments_confirmed",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    confirmed_at = models.DateTimeField(null=True, blank=True, db_index=True)

    # --- Receipt (§2.C 'Automatic receipt generation') ----------------------
    receipt_number = models.CharField(
        max_length=32, blank=True, default="",
        help_text="Auto-generated on confirmation.",
    )

    notes = models.TextField(blank=True, default="")

    objects = ActivePaymentManager()
    all_objects = AllPaymentManager()

    class Meta(BaseModel.Meta):
        ordering = ["-received_at", "-created_at"]
        verbose_name = "Payment"
        verbose_name_plural = "Payments"
        indexes = [
            models.Index(fields=["invoice", "confirmed_at"]),
            models.Index(fields=["method", "received_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name="payment_amount_positive",
            ),
        ]

    def __str__(self):
        status = "confirmed" if self.confirmed_at else "pending"
        return f"{self.amount} {self.currency} ({status})"

    @property
    def is_confirmed(self):
        return self.confirmed_at is not None