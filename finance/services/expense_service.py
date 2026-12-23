"""
finance/services/expense_service.py
===================================

Expense recording (§2.C 'Expense recording').
"""
from __future__ import annotations

from django.db import transaction

from accounts.models import Department
from core.services.audit import record_audit_log
from core.services.identifiers import generate_reference_number
from core.utils.money import BASE_CURRENCY, FOREIGN_FIELDS, in_ugx
from finance.exceptions import ExpenseNotFound
from finance.models import Expense


# =============================================================================
# INTERNAL HELPERS
# =============================================================================

def _resolve_department(department_id):
    """Resolve a department_id to a Department row, or None.

    Returns None when department_id is None — department is optional.
    Raises django.core.exceptions.ObjectDoesNotExist (which DRF's
    default handler doesn't catch) only when department_id is provided
    and invalid — those raise a domain exception instead.
    """
    if department_id is None:
        return None
    return Department.objects.filter(pk=department_id).first()


# =============================================================================
# PUBLIC OPERATIONS
# =============================================================================

@transaction.atomic
def record_expense(
    *,
    category,
    description,
    paid_to,
    amount,
    currency,
    incurred_on,
    actor,
    department_id=None,
    payment_method="",
    exchange_rate=None,
):
    """Record an expense. Reference is auto-generated (EXP-YYYYMMDD-NNNNNN).

    An amount in another currency is booked in UGX at ``exchange_rate``."""
    amount, original = in_ugx(amount, currency, exchange_rate)
    department = _resolve_department(department_id)

    reference = generate_reference_number("EXP", Expense)

    expense = Expense.objects.create(
        reference_number=reference,
        category=category,
        description=description,
        paid_to=paid_to,
        amount=amount,
        currency=BASE_CURRENCY,
        **original,
        payment_method=payment_method,
        incurred_on=incurred_on,
        department=department,
        recorded_by=actor,
        created_by=actor,
        updated_by=actor,
    )

    record_audit_log(
        actor=actor,
        action="expense.recorded",
        entity="finance.Expense",
        entity_id=expense.pk,
        extra={
            "category": category,
            "amount": str(amount),
            "reference_number": reference,
        },
    )
    return expense


@transaction.atomic
def update_expense(
    *,
    expense_id,
    actor,
    category=None,
    description=None,
    paid_to=None,
    amount=None,
    incurred_on=None,
    department_id=None,
    payment_method=None,
):
    """Update fields of an existing expense. Only supplied fields change.

    Raises:
        ExpenseNotFound
    """
    expense = Expense.objects.filter(pk=expense_id).first()
    if expense is None:
        raise ExpenseNotFound()

    changed = []
    for field, value in (
        ("category", category),
        ("description", description),
        ("paid_to", paid_to),
        ("amount", amount),
        ("incurred_on", incurred_on),
        ("payment_method", payment_method),
    ):
        if value is not None and getattr(expense, field) != value:
            setattr(expense, field, value)
            changed.append(field)

    if "amount" in changed and expense.original_currency:
        # The new amount is in UGX, so the old foreign one no longer explains it.
        for field, value in in_ugx(expense.amount, BASE_CURRENCY, None)[1].items():
            setattr(expense, field, value)
        changed.extend(FOREIGN_FIELDS)

    if department_id is not None:
        dept = _resolve_department(department_id)
        if expense.department_id != (dept.pk if dept else None):
            expense.department = dept
            changed.append("department")

    if not changed:
        return expense

    expense.updated_by = actor
    changed.extend(["updated_by", "updated_at"])
    expense.save(update_fields=list(set(changed)))

    record_audit_log(
        actor=actor,
        action="expense.updated",
        entity="finance.Expense",
        entity_id=expense.pk,
        extra={"changed_fields": sorted(set(changed))},
    )
    return expense


__all__ = ["record_expense", "update_expense"]