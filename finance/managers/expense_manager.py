"""finance/managers/expense_manager.py"""
from core.models import ActiveManager, AllObjectsManager
from finance.querysets.expense_qs import ExpenseQuerySet


class ActiveExpenseManager(ActiveManager.from_queryset(ExpenseQuerySet)):
    pass


class AllExpenseManager(AllObjectsManager.from_queryset(ExpenseQuerySet)):
    pass