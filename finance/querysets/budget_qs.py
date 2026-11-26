"""finance/querysets/budget_qs.py — query helpers for Budget."""
from core.models import SoftDeleteQuerySet
from finance.constants import BudgetStatus


class BudgetQuerySet(SoftDeleteQuerySet):

    def for_department(self, department_id):
        return self.filter(department_id=department_id)

    def approved(self):
        return self.filter(status=BudgetStatus.APPROVED)

    def open_budgets(self):
        return self.filter(status__in=[BudgetStatus.DRAFT, BudgetStatus.APPROVED])

    def covering_date(self, day):
        return self.filter(period_start__lte=day, period_end__gte=day)