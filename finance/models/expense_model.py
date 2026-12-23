"""finance/models/expense_model.py — §2.C 'Expense recording'."""
from django.conf import settings
from django.db import models

from accounts.models import Department
from core.constants.choices import PaymentMethod
from core.models import BaseModel
from core.utils.money import ForeignAmountMixin
from finance.constants import ExpenseCategory
from finance.managers.expense_manager import (
    ActiveExpenseManager,
    AllExpenseManager,
)


class Expense(ForeignAmountMixin, BaseModel):
    # --- Identity -----------------------------------------------------------
    reference_number = models.CharField(
        max_length=32, unique=True, db_index=True,
        help_text="Auto-generated, e.g. EXP-20261015-000042.",
    )

    # --- What it was for ----------------------------------------------------
    category = models.CharField(
        max_length=20, choices=ExpenseCategory.choices, db_index=True,
    )
    description = models.TextField()
    paid_to = models.CharField(max_length=200)

    # --- Money --------------------------------------------------------------
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default="UGX")
    # How it was paid out. Drives the cash and bank columns of the cashbook.
    payment_method = models.CharField(
        max_length=20, choices=PaymentMethod.choices, blank=True, default="",
        help_text="Empty on expenses recorded before this was asked for.",
    )

    # --- When & where -------------------------------------------------------
    incurred_on = models.DateField(db_index=True)
    department = models.ForeignKey(
        Department, related_name="expenses",
        null=True, blank=True, on_delete=models.SET_NULL,
    )

    # --- Source -------------------------------------------------------------
    # Set when the expense was created by paying a requisition
    # (Requisition spec §9: "When payment is processed: recorded in
    # expense ledger").
    requisition = models.OneToOneField(
        "requisitions.Requisition", related_name="expense",
        null=True, blank=True, on_delete=models.SET_NULL,
    )

    # --- Who recorded it ----------------------------------------------------
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="expenses_recorded",
        null=True, blank=True, on_delete=models.SET_NULL,
    )

    objects = ActiveExpenseManager()
    all_objects = AllExpenseManager()

    class Meta(BaseModel.Meta):
        ordering = ["-incurred_on", "-created_at"]
        verbose_name = "Expense"
        verbose_name_plural = "Expenses"
        indexes = [
            models.Index(fields=["category", "incurred_on"]),
            models.Index(fields=["department", "incurred_on"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name="expense_amount_positive",
            ),
        ]

    def __str__(self):
        return f"{self.reference_number} — {self.amount} {self.currency}"