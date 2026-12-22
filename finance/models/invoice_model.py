"""
finance/models/invoice_model.py — §2.C 'Invoice generation'.

An invoice is a bill issued to a client for a service period. It is
the anchor of the payment-confirmation gate: the checker installed by
Finance looks for a confirmed Payment whose Invoice covers the
requested airtime date.
"""
from django.conf import settings
from django.db import models

from accounts.models import Department
from clients.models import Client
from core.models import BaseModel
from finance.constants import InvoiceStatus, RevenueCategory
from finance.managers.invoice_manager import (
    ActiveInvoiceManager,
    AllInvoiceManager,
)


class Invoice(BaseModel):
    # --- Identity -----------------------------------------------------------
    reference_number = models.CharField(
        max_length=32, unique=True, db_index=True,
        help_text="Auto-generated, e.g. INV-20261015-000123.",
    )
    client = models.ForeignKey(
        Client, related_name="invoices", on_delete=models.PROTECT,
    )

    # --- What it's for ------------------------------------------------------
    category = models.CharField(
        max_length=20,
        choices=RevenueCategory.choices,
        default=RevenueCategory.ADVERTISEMENT,
        db_index=True,
    )
    description = models.TextField(
        blank=True, default="",
        help_text="What the client is being billed for.",
    )
    # Optional: the program this invoice pays for. Drives "revenue by
    # program" (§2.C) and lets the airing gate match a slot to the
    # invoice for its own program.
    program = models.ForeignKey(
        "programs.Program", related_name="invoices",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    # Optional: the department that earned this money, for "revenue by
    # department" (§2.C). When empty, the program's department is used.
    department = models.ForeignKey(
        Department, related_name="invoices",
        null=True, blank=True, on_delete=models.SET_NULL,
    )

    # --- Money --------------------------------------------------------------
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default="UGX")

    # --- Service period -----------------------------------------------------
    # Used by the payment-confirmation gate: given a scheduled airtime,
    # the gate finds invoices whose period covers it.
    period_start = models.DateField(db_index=True)
    period_end = models.DateField(db_index=True)

    # --- Lifecycle ----------------------------------------------------------
    status = models.CharField(
        max_length=10,
        choices=InvoiceStatus.choices,
        default=InvoiceStatus.DRAFT,
        db_index=True,
    )
    issued_at = models.DateTimeField(null=True, blank=True)
    due_at = models.DateField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    # --- Who did it ---------------------------------------------------------
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="invoices_issued",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="invoices_cancelled",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_reason = models.TextField(blank=True, default="")

    objects = ActiveInvoiceManager()
    all_objects = AllInvoiceManager()

    class Meta(BaseModel.Meta):
        ordering = ["-issued_at", "-created_at"]
        verbose_name = "Invoice"
        verbose_name_plural = "Invoices"
        indexes = [
            models.Index(fields=["client", "status"]),
            models.Index(fields=["status", "due_at"]),
            models.Index(fields=["period_start", "period_end"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(period_end__gte=models.F("period_start")),
                name="invoice_period_ordered",
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gte=0),
                name="invoice_amount_non_negative",
            ),
        ]

    def __str__(self):
        return f"{self.reference_number} — {self.client} ({self.amount} {self.currency})"

    # --- Derived helpers ----------------------------------------------------

    @property
    def confirmed_paid_total(self):
        """Sum of confirmed payments against this invoice."""
        from django.db.models import Sum
        total = (
            self.payments.filter(confirmed_at__isnull=False, is_deleted=False)
            .aggregate(total=Sum("amount"))
            .get("total")
        )
        return total or 0

    @property
    def outstanding_balance(self):
        """Amount still owed on this invoice."""
        return self.amount - self.confirmed_paid_total