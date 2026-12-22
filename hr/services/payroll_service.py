"""
hr/services/payroll_service.py
==============================

Employee welfare: NSSF and PAYE calculation, the payroll sheet, and
paying salaries and allowances.

Figures per employee (monthly):
    gross      SalaryStructure.gross_monthly (the active structure)
    nssf       gross x HRSettings.nssf_employee_percent
    paye       sum over the employee's nationality bands of
               rate x (gross inside the band)
    net        gross - nssf - paye
    allowance  housing + transport + other allowances

PAYE is worked out on the gross salary; allowances are paid as they are,
as in the reference workflow ("Pay only allowances" pays the allowance
column untouched).

Paying rules
------------
- Only active employees can be paid.
- An employee's salary is paid once per month, and so is their
  allowance. Paying twice raises a BusinessRuleViolation naming who was
  already paid, so a double click never pays anyone twice.
- Every run is booked as one Finance expense (category Salaries), so the
  cashbook and expense reports show payroll without re-entry.
"""
from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from core.constants.choices import Nationality
from core.exceptions import BusinessRuleViolation
from core.services.audit import record_audit_log
from core.services.identifiers import generate_reference_number
from hr.constants import PayType
from hr.models import HRSettings, PayeBand, PayrollLine, PayrollRun, SalaryStructure

ZERO = Decimal("0")
CENT = Decimal("0.01")


def _money(value):
    return Decimal(value or 0).quantize(CENT, rounding=ROUND_HALF_UP)


# =============================================================================
# SETTINGS AND CALCULATION
# =============================================================================

def get_hr_settings():
    settings_row, _ = HRSettings.objects.get_or_create(pk=1)
    return settings_row


@transaction.atomic
def update_hr_settings(*, actor, **changes):
    row = get_hr_settings()
    changed = []
    for field, value in changes.items():
        if value is not None and getattr(row, field) != value:
            setattr(row, field, value)
            changed.append(field)
    if changed:
        row.updated_by = actor
        row.save()
        record_audit_log(
            actor=actor, action="hr.settings.updated", entity="hr.HRSettings",
            entity_id=row.pk, extra={f: str(getattr(row, f)) for f in changed},
        )
    return row


def _bands_by_nationality():
    bands = {}
    for band in PayeBand.objects.all():
        bands.setdefault(band.nationality, []).append(band)
    return bands


def compute_paye(gross, nationality=Nationality.UGANDAN, *, bands=None):
    """Monthly PAYE on ``gross`` for ``nationality``."""
    gross = Decimal(gross or 0)
    if bands is None:
        bands = _bands_by_nationality()
    tax = ZERO
    for band in bands.get(nationality, []):
        if gross <= band.lower_bound:
            continue
        top = gross if band.upper_bound is None else min(gross, band.upper_bound)
        tax += (top - band.lower_bound) * band.rate_percent / 100
    return _money(tax)


def compute_nssf(gross, *, percent=None):
    if percent is None:
        percent = get_hr_settings().nssf_employee_percent
    return _money(Decimal(gross or 0) * Decimal(percent) / 100)


def first_of_month(value):
    """Accepts a date or 'YYYY-MM' / 'YYYY-MM-DD'; returns the month's first day."""
    if value is None or value == "":
        today = timezone.localdate()
        return today.replace(day=1)
    if isinstance(value, date):
        return value.replace(day=1)
    parts = str(value).split("-")
    try:
        return date(int(parts[0]), int(parts[1]), 1)
    except (ValueError, IndexError):
        raise BusinessRuleViolation(
            message="Period must look like YYYY-MM.", code="HR_PAYROLL_BAD_PERIOD",
        ) from None


def _employee_queryset():
    User = get_user_model()
    return (
        User.objects.filter(is_active_staff=True, is_active=True)
        .select_related("employee_type")
        .order_by("last_name", "first_name")
    )


def _figures(employee, structure, *, nssf_percent, bands):
    gross = _money(structure.gross_monthly) if structure else ZERO
    nssf = compute_nssf(gross, percent=nssf_percent)
    paye = compute_paye(gross, employee.nationality, bands=bands)
    allowance = ZERO
    if structure:
        allowance = _money(
            structure.housing_allowance + structure.transport_allowance + structure.other_allowances
        )
    return {
        "gross_salary": gross,
        "nssf": nssf,
        "paye": paye,
        "net_salary": _money(gross - nssf - paye),
        "allowance": allowance,
    }


def payroll_sheet(*, period=None, employee_type_id=None):
    """The Employee Welfare grid: one row per active employee with this
    month's figures and whether their salary / allowance is already paid."""
    period = first_of_month(period)
    hr_settings = get_hr_settings()
    bands = _bands_by_nationality()

    employees = _employee_queryset()
    if employee_type_id:
        employees = employees.filter(employee_type_id=employee_type_id)
    employees = list(employees)

    structures = {
        s.user_id: s
        for s in SalaryStructure.objects.filter(
            is_active=True, user_id__in=[e.pk for e in employees],
        )
    }
    paid = PayrollLine.objects.filter(period=period, employee_id__in=[e.pk for e in employees])
    salary_paid = set(paid.filter(includes_salary=True).values_list("employee_id", flat=True))
    allowance_paid = set(paid.filter(includes_allowance=True).values_list("employee_id", flat=True))

    rows = []
    totals = {k: ZERO for k in ("gross_salary", "nssf", "paye", "net_salary", "allowance")}
    for emp in employees:
        structure = structures.get(emp.pk)
        figures = _figures(emp, structure, nssf_percent=hr_settings.nssf_employee_percent, bands=bands)
        for key in totals:
            totals[key] += figures[key]
        rows.append({
            "employee": str(emp.pk),
            "employee_id": emp.employee_id,
            "full_name": emp.get_full_name() or emp.username,
            "first_name": emp.first_name,
            "last_name": emp.last_name,
            "employee_type": str(emp.employee_type_id) if emp.employee_type_id else None,
            "employee_type_name": emp.employee_type.name if emp.employee_type_id else "",
            "job_title": emp.job_title,
            "nationality": emp.nationality,
            "salary_structure": str(structure.pk) if structure else None,
            "housing_allowance": _money(structure.housing_allowance) if structure else ZERO,
            "transport_allowance": _money(structure.transport_allowance) if structure else ZERO,
            "other_allowances": _money(structure.other_allowances) if structure else ZERO,
            **figures,
            "salary_paid": emp.pk in salary_paid,
            "allowance_paid": emp.pk in allowance_paid,
        })

    totals = {k: _money(v) for k, v in totals.items()}
    totals["net_plus_nssf_plus_paye"] = _money(totals["net_salary"] + totals["nssf"] + totals["paye"])
    totals["salary_plus_allowances"] = _money(totals["net_salary"] + totals["allowance"])
    return {
        "period": period,
        "currency": hr_settings.currency,
        "nssf_employee_percent": hr_settings.nssf_employee_percent,
        "nssf_employer_percent": hr_settings.nssf_employer_percent,
        "rows": rows,
        "totals": totals,
    }


# =============================================================================
# PAYING
# =============================================================================

@transaction.atomic
def pay_payroll(*, actor, employee_ids, pay_type, money_source, period=None, paid_on=None, notes=""):
    """Pay the selected employees for ``period`` and book the expense."""
    from finance.constants import ExpenseCategory
    from finance.services import record_expense

    period = first_of_month(period)
    paid_on = paid_on or timezone.localdate()
    if pay_type not in PayType.values:
        raise BusinessRuleViolation(message="Unknown pay type.", code="HR_PAYROLL_BAD_PAY_TYPE")
    pays_salary = pay_type in (PayType.ALL, PayType.SALARIES)
    pays_allowance = pay_type in (PayType.ALL, PayType.ALLOWANCES)

    ids = list(dict.fromkeys(str(i) for i in employee_ids or []))
    if not ids:
        raise BusinessRuleViolation(
            message="Tick at least one employee to pay.", code="HR_PAYROLL_NOBODY_SELECTED",
        )
    employees = list(_employee_queryset().filter(pk__in=ids))
    if len(employees) != len(ids):
        raise BusinessRuleViolation(
            message="Only active employees can be paid.", code="HR_PAYROLL_INACTIVE_EMPLOYEE",
        )

    # --- Never pay anyone twice for the same month -------------------------
    existing = PayrollLine.objects.select_for_update().filter(period=period, employee_id__in=ids)
    clashes = set()
    if pays_salary:
        clashes |= set(existing.filter(includes_salary=True).values_list("employee_name", flat=True))
    if pays_allowance:
        clashes |= set(existing.filter(includes_allowance=True).values_list("employee_name", flat=True))
    if clashes:
        what = {PayType.ALL: "salary or allowance", PayType.SALARIES: "salary",
                PayType.ALLOWANCES: "allowance"}[pay_type]
        raise BusinessRuleViolation(
            message=(
                f"Already paid their {what} for {period:%B %Y}: "
                + ", ".join(sorted(clashes)) + ". Untick them and try again."
            ),
            code="HR_PAYROLL_ALREADY_PAID",
            extra={"employees": sorted(clashes)},
        )

    hr_settings = get_hr_settings()
    bands = _bands_by_nationality()
    structures = {
        s.user_id: s for s in SalaryStructure.objects.filter(is_active=True, user_id__in=ids)
    }

    run = PayrollRun.objects.create(
        reference_number=generate_reference_number("PAY", PayrollRun),
        period=period, pay_type=pay_type, money_source=money_source,
        paid_on=paid_on, currency=hr_settings.currency, notes=notes or "",
        paid_by=actor, created_by=actor, updated_by=actor,
    )

    totals = {k: ZERO for k in ("gross_salary", "nssf", "paye", "net_salary", "allowance", "amount_paid")}
    paid_count = 0
    for emp in employees:
        f = _figures(emp, structures.get(emp.pk), nssf_percent=hr_settings.nssf_employee_percent, bands=bands)
        line = {
            "gross_salary": f["gross_salary"] if pays_salary else ZERO,
            "nssf": f["nssf"] if pays_salary else ZERO,
            "paye": f["paye"] if pays_salary else ZERO,
            "net_salary": f["net_salary"] if pays_salary else ZERO,
            "allowance": f["allowance"] if pays_allowance else ZERO,
        }
        line["amount_paid"] = _money(line["net_salary"] + line["allowance"])
        if line["amount_paid"] <= 0:
            # Nothing set for them (e.g. no allowance): leave them unpaid so
            # they can still be paid later this month once pay is set.
            continue
        paid_count += 1
        PayrollLine.objects.create(
            run=run, employee=emp, period=period,
            employee_name=emp.get_full_name() or emp.username,
            employee_type_name=emp.employee_type.name if emp.employee_type_id else "",
            includes_salary=pays_salary, includes_allowance=pays_allowance,
            created_by=actor, updated_by=actor, **line,
        )
        for key in totals:
            totals[key] += line[key]

    if totals["amount_paid"] <= 0:
        raise BusinessRuleViolation(
            message="Nothing to pay: the ticked employees have no salary or allowance set.",
            code="HR_PAYROLL_NOTHING_TO_PAY",
        )

    run.total_gross = totals["gross_salary"]
    run.total_nssf = totals["nssf"]
    run.total_paye = totals["paye"]
    run.total_net = totals["net_salary"]
    run.total_allowances = totals["allowance"]
    run.total_paid = totals["amount_paid"]
    run.expense = record_expense(
        category=ExpenseCategory.SALARIES,
        description=(
            f"Payroll {run.reference_number}: {run.get_pay_type_display().lower()} "
            f"for {period:%B %Y}, {paid_count} employee(s), paid by {run.get_money_source_display().lower()}."
        ),
        paid_to="Staff payroll",
        amount=run.total_paid,
        currency=run.currency,
        incurred_on=paid_on,
        payment_method=run.money_source,
        actor=actor,
    )
    run.save()

    record_audit_log(
        actor=actor, action="hr.payroll.paid", entity="hr.PayrollRun", entity_id=run.pk,
        extra={
            "reference": run.reference_number, "period": str(period), "pay_type": pay_type,
            "employees": paid_count, "total_paid": str(run.total_paid),
        },
    )
    return run


__all__ = [
    "compute_nssf",
    "compute_paye",
    "first_of_month",
    "get_hr_settings",
    "pay_payroll",
    "payroll_sheet",
    "update_hr_settings",
]
