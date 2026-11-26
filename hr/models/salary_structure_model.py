"""
hr/models/salary_structure_model.py
===================================

A staff member's salary structure — the terms of their pay.

§2.D lists salary structure as optional. It is included because:
- §2.D "Salary structure (optional)" is a named spec feature.
- The Reports module (§2.F) and the finance module need a source of
  truth for "what does this role cost the station".

Access restriction
------------------
Salary fields are classified. Only roles holding HRPermission.VIEW_SALARY
(HR Officer, Station Manager, Director, Admin by default) may read them.
The model itself does not enforce this — the serializers and API
permissions do. The model layer cannot know who is asking.

Design rules
------------
- A staff member has at most one ACTIVE salary structure at a time.
  Historical structures are kept (is_active=False) for audit and for
  computing retroactive adjustments.
- ``currency`` is explicit even though the station operates in UGX.
  Explicit is safer than implicit — if the station ever pays a
  contractor in USD, no migration is needed.
- Amounts are DecimalField, never Float. Money is not a float.
- ``effective_from`` anchors the structure in time. A structure is
  "the terms effective as of date X". Superseding one structure with
  another is the standard pattern: set the old one's is_active=False,
  create the new one.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import BaseModel
from hr.managers.salary_structure_manager import (
    ActiveSalaryStructureManager,
    AllSalaryStructureManager,
)


# --- Module-level defaults ---------------------------------------------------
DEFAULT_CURRENCY = "UGX"


class SalaryStructure(BaseModel):
    """
    A staff member's pay terms, effective from a given date.

    Invariant: for a given user, at most one live row with
    ``is_active=True``. Enforced by a partial unique constraint.
    """

    # --- Identity -----------------------------------------------------------
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="salary_structures",
        on_delete=models.CASCADE,
        help_text="The staff member this structure belongs to.",
    )

    # --- Pay terms ----------------------------------------------------------
    gross_monthly = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        help_text="Monthly gross pay, in the structure's currency.",
    )
    currency = models.CharField(
        max_length=3,
        default=DEFAULT_CURRENCY,
        help_text="ISO-4217 currency code. Defaults to the station currency.",
    )

    # --- Allowances ---------------------------------------------------------
    housing_allowance = models.DecimalField(
        max_digits=14, decimal_places=2, default=0,
    )
    transport_allowance = models.DecimalField(
        max_digits=14, decimal_places=2, default=0,
    )
    other_allowances = models.DecimalField(
        max_digits=14, decimal_places=2, default=0,
    )

    # --- Effective dating ---------------------------------------------------
    effective_from = models.DateField(
        default=timezone.localdate,
        db_index=True,
        help_text="The date from which these terms take effect.",
    )
    is_active = models.BooleanField(
        default=True,
        db_index=True,
        help_text=(
            "True for the current structure. Set to False when superseded. "
            "At most one live row per user may be active."
        ),
    )

    # --- Context ------------------------------------------------------------
    notes = models.TextField(
        blank=True, default="",
        help_text="Internal HR notes. Not for payroll output.",
    )

    # --- Managers -----------------------------------------------------------
    objects = ActiveSalaryStructureManager()
    all_objects = AllSalaryStructureManager()

    class Meta(BaseModel.Meta):
        ordering = ["-effective_from", "-created_at"]
        verbose_name = "Salary structure"
        verbose_name_plural = "Salary structures"
        indexes = [
            models.Index(fields=["user", "-effective_from"]),
            models.Index(fields=["is_active", "user"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(is_active=True, is_deleted=False),
                name="unique_active_salary_per_user",
            ),
            models.CheckConstraint(
                condition=models.Q(gross_monthly__gte=0),
                name="salary_gross_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(housing_allowance__gte=0),
                name="salary_housing_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(transport_allowance__gte=0),
                name="salary_transport_non_negative",
            ),
            models.CheckConstraint(
                condition=models.Q(other_allowances__gte=0),
                name="salary_other_non_negative",
            ),
        ]

    def __str__(self):
        status = "active" if self.is_active else "superseded"
        return f"{self.user} — {self.gross_monthly} {self.currency}/mo ({status})"

    @property
    def total_monthly(self):
        """Gross + all allowances. The station's actual monthly cost."""
        return (
            self.gross_monthly
            + self.housing_allowance
            + self.transport_allowance
            + self.other_allowances
        )


__all__ = ["DEFAULT_CURRENCY", "SalaryStructure"]