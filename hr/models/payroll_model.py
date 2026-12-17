"""
hr/models/payroll_model.py
==========================

Employee welfare: the payroll settings HR keeps (NSSF percent, PAYE
bands, official leave days) and the record of every salary and
allowance payment.

HRSettings
    One row (pk=1). NSSF percentages and the yearly leave entitlement.
PayeBand
    Monthly PAYE bands per nationality. Tax is the sum over the bands of
    ``rate% x (the part of gross pay inside the band)``. Bands may
    overlap: the Uganda "extra 10% above UGX 10 million" is simply a
    second band from 10,000,000 with no upper limit.
PayrollRun / PayrollLine
    One "Pay all / Pay only salaries / Pay only allowances" click. Lines
    keep a snapshot of each employee's figures so later pay changes never
    rewrite payment history. The run's total is booked as a Salaries
    expense in Finance.
"""
from decimal import Decimal

from django.conf import settings
from django.db import models

from core.constants.choices import Nationality, PaymentMethod
from core.models import BaseModel
from hr.constants import PayType


class HRSettings(models.Model):
    """Station-wide HR settings. Always read through ``get_hr_settings``."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    nssf_employee_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("5"),
        help_text="Employee's NSSF share, deducted from gross pay.",
    )
    nssf_employer_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal("10"),
        help_text="Employer's NSSF share, paid on top of gross pay (not deducted).",
    )
    official_leave_days = models.PositiveSmallIntegerField(
        default=21, help_text="Annual leave days each employee is entitled to per year.",
    )
    currency = models.CharField(max_length=3, default="UGX")
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="+",
        null=True, blank=True, on_delete=models.SET_NULL,
    )

    class Meta:
        verbose_name = "HR settings"
        verbose_name_plural = "HR settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return "HR settings"


class PayeBand(BaseModel):
    nationality = models.CharField(max_length=20, choices=Nationality.choices, db_index=True)
    lower_bound = models.DecimalField(
        max_digits=14, decimal_places=2,
        help_text="Monthly gross pay above which this band starts.",
    )
    upper_bound = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text="Where the band ends. Empty means no upper limit.",
    )
    rate_percent = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        ordering = ["-nationality", "lower_bound", "upper_bound"]  # Ugandan first
        verbose_name = "PAYE band"
        verbose_name_plural = "PAYE bands"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(upper_bound__isnull=True) | models.Q(upper_bound__gt=models.F("lower_bound")),
                name="paye_band_upper_above_lower",
            ),
            models.CheckConstraint(
                condition=models.Q(lower_bound__gte=0) & models.Q(rate_percent__gte=0) & models.Q(rate_percent__lte=100),
                name="paye_band_values_in_range",
            ),
        ]

    def __str__(self):
        upper = self.upper_bound if self.upper_bound is not None else "∞"
        return f"{self.get_nationality_display()}: {self.lower_bound}–{upper} @ {self.rate_percent}%"


class PayrollRun(BaseModel):
    reference_number = models.CharField(max_length=32, unique=True)
    period = models.DateField(db_index=True, help_text="First day of the month being paid.")
    pay_type = models.CharField(max_length=20, choices=PayType.choices)
    money_source = models.CharField(max_length=20, choices=PaymentMethod.choices)
    paid_on = models.DateField(db_index=True)
    currency = models.CharField(max_length=3, default="UGX")

    total_gross = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    total_nssf = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    total_paye = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    total_net = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    total_allowances = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    total_paid = models.DecimalField(max_digits=16, decimal_places=2, default=0)

    expense = models.OneToOneField(
        "finance.Expense", related_name="payroll_run",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    notes = models.TextField(blank=True, default="")
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="payroll_runs_paid",
        null=True, blank=True, on_delete=models.SET_NULL,
    )

    class Meta:
        ordering = ["-paid_on", "-created_at"]
        verbose_name = "Payroll run"
        verbose_name_plural = "Payroll runs"

    def __str__(self):
        return f"{self.reference_number} ({self.get_pay_type_display()}, {self.period:%b %Y})"


class PayrollLine(BaseModel):
    run = models.ForeignKey(PayrollRun, related_name="lines", on_delete=models.CASCADE)
    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="payroll_lines", on_delete=models.PROTECT,
    )
    # Snapshot, so history never changes when the employee record does.
    employee_name = models.CharField(max_length=200)
    employee_type_name = models.CharField(max_length=80, blank=True, default="")
    period = models.DateField(db_index=True)
    includes_salary = models.BooleanField(default=False)
    includes_allowance = models.BooleanField(default=False)

    gross_salary = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    nssf = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    paye = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    net_salary = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    allowance = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    amount_paid = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    class Meta:
        ordering = ["employee_name"]
        verbose_name = "Payroll line"
        verbose_name_plural = "Payroll lines"
        indexes = [models.Index(fields=["employee", "period"])]

    def __str__(self):
        return f"{self.employee_name} {self.period:%b %Y}: {self.amount_paid}"


__all__ = ["HRSettings", "PayeBand", "PayrollLine", "PayrollRun"]
