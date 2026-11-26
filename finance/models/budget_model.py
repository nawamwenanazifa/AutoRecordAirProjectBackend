"""finance/models/budget_model.py — §2.C 'Budget tracking'."""
from django.conf import settings
from django.db import models

from accounts.models import Department
from core.models import BaseModel
from finance.constants import BudgetStatus
from finance.managers.budget_manager import (
    ActiveBudgetManager,
    AllBudgetManager,
)


class Budget(BaseModel):
    # --- Identity -----------------------------------------------------------
    name = models.CharField(max_length=200)
    department = models.ForeignKey(
        Department, related_name="budgets",
        null=True, blank=True, on_delete=models.SET_NULL,
    )

    # --- Period -------------------------------------------------------------
    period_start = models.DateField(db_index=True)
    period_end = models.DateField(db_index=True)

    # --- Money --------------------------------------------------------------
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    currency = models.CharField(max_length=3, default="UGX")

    # --- Lifecycle ----------------------------------------------------------
    status = models.CharField(
        max_length=10,
        choices=BudgetStatus.choices,
        default=BudgetStatus.DRAFT,
        db_index=True,
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="budgets_approved",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    notes = models.TextField(blank=True, default="")

    objects = ActiveBudgetManager()
    all_objects = AllBudgetManager()

    class Meta(BaseModel.Meta):
        ordering = ["-period_start", "department__name"]
        verbose_name = "Budget"
        verbose_name_plural = "Budgets"
        indexes = [
            models.Index(fields=["department", "period_start"]),
            models.Index(fields=["status", "period_start"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(period_end__gte=models.F("period_start")),
                name="budget_period_ordered",
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gte=0),
                name="budget_amount_non_negative",
            ),
        ]

    def __str__(self):
        dept = self.department.name if self.department else "All"
        return f"{self.name} ({dept}, {self.period_start} → {self.period_end})"