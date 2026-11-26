"""
finance/selectors/expense_selectors.py
======================================

Read-side helpers for Expense.
"""
from finance.models import Expense


def list_expenses(*, filters=None):
    """Return a filtered, eager-loaded Expense queryset.

    Accepted filter keys:
        category    — ExpenseCategory value
        department  — Department UUID
        start       — inclusive lower bound on incurred_on
        end         — inclusive upper bound on incurred_on
        search      — substring match on description, paid_to, reference
    """
    qs = Expense.objects.select_related("department", "recorded_by")

    if not filters:
        return qs

    if category := filters.get("category"):
        qs = qs.of_category(category)
    if department := filters.get("department"):
        qs = qs.for_department(department)
    if start := filters.get("start"):
        qs = qs.filter(incurred_on__gte=start)
    if end := filters.get("end"):
        qs = qs.filter(incurred_on__lte=end)
    if term := filters.get("search"):
        qs = qs.search(term)

    return qs


def get_expense(*, expense_id):
    return (
        Expense.objects
        .select_related("department", "recorded_by")
        .filter(pk=expense_id)
        .first()
    )