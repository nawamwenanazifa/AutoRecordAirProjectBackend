"""
finance/selectors/budget_selectors.py
=====================================

Read-side helpers for Budget.
"""
from finance.models import Budget


def list_budgets(*, filters=None):
    """Return a filtered, eager-loaded Budget queryset.

    Accepted filter keys:
        department — Department UUID
        status     — BudgetStatus value
        open       — truthy to only return DRAFT + APPROVED budgets
        start      — inclusive lower bound on period_start
        end        — inclusive upper bound on period_end
    """
    qs = Budget.objects.select_related("department", "approved_by")

    if not filters:
        return qs

    if department := filters.get("department"):
        qs = qs.for_department(department)
    if status := filters.get("status"):
        qs = qs.filter(status=status)
    if filters.get("open") in ("true", "True", True):
        qs = qs.open_budgets()
    if start := filters.get("start"):
        qs = qs.filter(period_start__gte=start)
    if end := filters.get("end"):
        qs = qs.filter(period_end__lte=end)

    return qs


def get_budget(*, budget_id):
    return (
        Budget.objects
        .select_related("department", "approved_by")
        .filter(pk=budget_id)
        .first()
    )