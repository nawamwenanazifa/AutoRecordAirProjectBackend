"""
finance/services/budget_service.py
==================================

Budget lifecycle (§2.C 'Budget tracking').

Lifecycle:
    DRAFT ──approve──▶ APPROVED ──close──▶ CLOSED

Once CLOSED, the budget is immutable — a new budget is created for the
next period rather than reopening history.
"""
from __future__ import annotations

from django.utils import timezone

from accounts.models import Department
from core.services.audit import record_audit_log
from finance.constants import BudgetStatus
from finance.exceptions import (
    BudgetAlreadyClosed,
    BudgetNotFound,
    InvalidBudgetPeriod,
)
from finance.models import Budget


# =============================================================================
# INTERNAL HELPERS
# =============================================================================

def _get_budget(budget_id):
    budget = Budget.objects.filter(pk=budget_id).first()
    if budget is None:
        raise BudgetNotFound()
    return budget


def _resolve_department(department_id):
    if department_id is None:
        return None
    return Department.objects.filter(pk=department_id).first()


# =============================================================================
# PUBLIC OPERATIONS
# =============================================================================

def create_budget(
    *,
    name,
    amount,
    currency,
    period_start,
    period_end,
    actor,
    department_id=None,
    notes="",
):
    """Create a budget in DRAFT state.

    Raises:
        InvalidBudgetPeriod — period_end before period_start
    """
    if period_end < period_start:
        raise InvalidBudgetPeriod()

    department = _resolve_department(department_id)

    budget = Budget.objects.create(
        name=name,
        department=department,
        period_start=period_start,
        period_end=period_end,
        amount=amount,
        currency=currency,
        status=BudgetStatus.DRAFT,
        notes=notes,
        created_by=actor,
        updated_by=actor,
    )

    record_audit_log(
        actor=actor,
        action="budget.created",
        entity="finance.Budget",
        entity_id=budget.pk,
        extra={
            "name": name,
            "amount": str(amount),
            "period_start": str(period_start),
            "period_end": str(period_end),
        },
    )
    return budget


def approve_budget(*, budget_id, actor):
    """Move DRAFT → APPROVED.

    Raises:
        BudgetNotFound
        BudgetAlreadyClosed
    """
    budget = _get_budget(budget_id)

    if budget.status == BudgetStatus.CLOSED:
        raise BudgetAlreadyClosed()

    budget.status = BudgetStatus.APPROVED
    budget.approved_by = actor
    budget.approved_at = timezone.now()
    budget.updated_by = actor
    budget.save(update_fields=[
        "status", "approved_by", "approved_at", "updated_by", "updated_at",
    ])

    record_audit_log(
        actor=actor,
        action="budget.approved",
        entity="finance.Budget",
        entity_id=budget.pk,
    )
    return budget


def close_budget(*, budget_id, actor):
    """Move APPROVED → CLOSED. Idempotent-safe via status guard."""
    budget = _get_budget(budget_id)

    if budget.status == BudgetStatus.CLOSED:
        raise BudgetAlreadyClosed()

    budget.status = BudgetStatus.CLOSED
    budget.updated_by = actor
    budget.save(update_fields=["status", "updated_by", "updated_at"])

    record_audit_log(
        actor=actor,
        action="budget.closed",
        entity="finance.Budget",
        entity_id=budget.pk,
    )
    return budget


__all__ = ["approve_budget", "close_budget", "create_budget"]