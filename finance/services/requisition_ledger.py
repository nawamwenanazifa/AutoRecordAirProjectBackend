"""
finance/services/requisition_ledger.py
======================================
Finance's side of the Requisition workflow (Requisition spec §8, §9).

Installed into the workflow at FinanceConfig.ready():

* ``check_requisition_budget`` — "Budget validation before approval".
  Run when the Station Manager approves and when the Director
  authorizes. The amount must fit in what is left of the APPROVED budget
  covering today, after paid expenses and other committed (authorized,
  unpaid) requisitions. The budget chosen on the requisition, or else the
  department's, and the budget for the whole station count. With none of
  them nothing is blocked, but the approvers are shown that no budget
  was checked.

* ``record_requisition_expense`` — "When payment is processed: recorded
  in expense ledger". Creates the Expense row, linked to the
  requisition, so it shows in the cash flow, expense report,
  department spending and budget-vs-actual figures.

"Committed expense" (§9 "When authorized: reserved in ledger") is not a
separate row: it is every AUTHORIZED requisition, see
``committed_total``. Keeping it derived avoids counting the same money
twice once it is paid.
"""
from __future__ import annotations

from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from core.services.audit import record_audit_log
from core.services.identifiers import generate_reference_number
from finance.constants import BudgetStatus
from finance.exceptions import BudgetExceeded
from finance.models import Budget, Expense


def committed_total(*, department=None, exclude_pk=None):
    """Sum of requisitions authorized by the Director but not yet paid."""
    from requisitions.constants import RequisitionStatus
    from requisitions.models import Requisition

    qs = Requisition.objects.filter(status=RequisitionStatus.AUTHORIZED)
    if department is not None:
        qs = qs.filter(department=department)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    return qs.aggregate(total=Sum("amount_requested"))["total"] or Decimal("0")


def budget_usage(budget, *, exclude_requisition_pk=None):
    """What a budget has been used for: ``spent``, ``committed``, ``remaining``.

    A budget without a department covers the whole station. Authorized
    requisitions count as committed only while the budget is running,
    because that is when they will be paid.
    """
    expenses = Expense.objects.filter(
        incurred_on__gte=budget.period_start, incurred_on__lte=budget.period_end,
    )
    if budget.department_id:
        expenses = expenses.filter(department_id=budget.department_id)
    spent = expenses.aggregate(total=Sum("amount"))["total"] or Decimal("0")

    committed = Decimal("0")
    if budget.period_start <= timezone.localdate() <= budget.period_end:
        committed = committed_total(department=budget.department, exclude_pk=exclude_requisition_pk)
    return {"spent": spent, "committed": committed, "remaining": budget.amount - spent - committed}


def budget_remaining(budget, *, exclude_requisition_pk=None):
    return budget_usage(budget, exclude_requisition_pk=exclude_requisition_pk)["remaining"]


def running_budgets():
    """Approved budgets that cover today."""
    today = timezone.localdate()
    return Budget.objects.filter(
        status=BudgetStatus.APPROVED, period_start__lte=today, period_end__gte=today,
    ).order_by("-period_start")


def budgets_for(requisition):
    """The running budgets a requisition has to fit in: the one chosen on it,
    or else its department's, and the one for the whole station."""
    running = running_budgets()
    own = running.filter(pk=requisition.budget_id).first() if requisition.budget_id else None
    if own is None and requisition.department_id:
        own = running.filter(department_id=requisition.department_id).first()
    station = running.filter(department__isnull=True).first()
    return list(dict.fromkeys(filter(None, [own, station])))


def check_requisition_budget(*, requisition, actor):
    for budget in budgets_for(requisition):
        remaining = budget_remaining(budget, exclude_requisition_pk=requisition.pk)
        if requisition.amount_requested > remaining:
            raise BudgetExceeded(
                message=(
                    f"{requisition.amount_requested} exceeds what is left of the "
                    f"'{budget.name}' budget ({remaining} remaining)."
                ),
            )


def record_requisition_expense(*, requisition, actor):
    if Expense.all_objects.filter(requisition=requisition).exists():
        return
    expense = Expense.objects.create(
        reference_number=generate_reference_number("EXP", Expense),
        category=requisition.category,
        description=f"{requisition.requisition_number}: {requisition.description}"[:2000],
        paid_to=(
            requisition.payee
            or requisition.requester.get_full_name()
            or requisition.requester.username
        )[:200],
        amount=requisition.amount_requested,
        currency=requisition.currency,
        original_amount=requisition.original_amount,
        original_currency=requisition.original_currency,
        exchange_rate=requisition.exchange_rate,
        payment_method=requisition.payment_method,
        incurred_on=timezone.localdate(),
        department_id=requisition.department_id,
        recorded_by=actor,
        requisition=requisition,
        created_by=actor,
        updated_by=actor,
    )
    record_audit_log(
        actor=actor,
        action="expense.recorded_from_requisition",
        entity="finance.Expense",
        entity_id=expense.pk,
        extra={
            "requisition_id": requisition.pk,
            "amount": expense.amount,
            "payment_reference": requisition.payment_reference,
        },
    )
    return expense


__all__ = [
    "budget_remaining",
    "budget_usage",
    "budgets_for",
    "check_requisition_budget",
    "committed_total",
    "record_requisition_expense",
    "running_budgets",
]
