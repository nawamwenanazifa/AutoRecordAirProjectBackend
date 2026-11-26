"""finance/querysets/expense_qs.py — query helpers for Expense."""
from core.models import SoftDeleteQuerySet


class ExpenseQuerySet(SoftDeleteQuerySet):

    def for_department(self, department_id):
        return self.filter(department_id=department_id)

    def of_category(self, category):
        return self.filter(category=category)

    def in_range(self, start, end):
        return self.filter(incurred_on__gte=start, incurred_on__lte=end)

    def search(self, term):
        if not term:
            return self
        from django.db.models import Q
        return self.filter(
            Q(description__icontains=term)
            | Q(paid_to__icontains=term)
            | Q(reference_number__icontains=term)
        )