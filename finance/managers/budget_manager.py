"""finance/managers/budget_manager.py"""
from core.models import ActiveManager, AllObjectsManager
from finance.querysets.budget_qs import BudgetQuerySet


class ActiveBudgetManager(ActiveManager.from_queryset(BudgetQuerySet)):
    pass


class AllBudgetManager(AllObjectsManager.from_queryset(BudgetQuerySet)):
    pass