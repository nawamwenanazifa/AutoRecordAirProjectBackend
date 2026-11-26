"""finance/api/filters.py — querystring filters for Finance endpoints."""
from django_filters import rest_framework as filters

from finance.models import Budget, Expense, Invoice, Payment


class InvoiceFilter(filters.FilterSet):
    client = filters.UUIDFilter(field_name="client_id")
    status = filters.CharFilter(field_name="status")
    start = filters.DateFilter(field_name="period_start", lookup_expr="gte")
    end = filters.DateFilter(field_name="period_end", lookup_expr="lte")
    search = filters.CharFilter(method="filter_search")

    class Meta:
        model = Invoice
        fields = ["client", "status", "start", "end", "search"]

    def filter_search(self, qs, name, value):
        return qs.search(value)


class PaymentFilter(filters.FilterSet):
    invoice = filters.UUIDFilter(field_name="invoice_id")
    client = filters.UUIDFilter(field_name="invoice__client_id")
    method = filters.CharFilter(field_name="method")
    confirmed = filters.BooleanFilter(method="filter_confirmed")
    received_start = filters.IsoDateTimeFilter(field_name="received_at", lookup_expr="gte")
    received_end = filters.IsoDateTimeFilter(field_name="received_at", lookup_expr="lte")

    class Meta:
        model = Payment
        fields = ["invoice", "client", "method", "confirmed",
                  "received_start", "received_end"]

    def filter_confirmed(self, qs, name, value):
        if value is True:
            return qs.confirmed()
        if value is False:
            return qs.unconfirmed()
        return qs


class ExpenseFilter(filters.FilterSet):
    category = filters.CharFilter(field_name="category")
    department = filters.UUIDFilter(field_name="department_id")
    start = filters.DateFilter(field_name="incurred_on", lookup_expr="gte")
    end = filters.DateFilter(field_name="incurred_on", lookup_expr="lte")
    search = filters.CharFilter(method="filter_search")

    class Meta:
        model = Expense
        fields = ["category", "department", "start", "end", "search"]

    def filter_search(self, qs, name, value):
        return qs.search(value)


class BudgetFilter(filters.FilterSet):
    department = filters.UUIDFilter(field_name="department_id")
    status = filters.CharFilter(field_name="status")
    start = filters.DateFilter(field_name="period_start", lookup_expr="gte")
    end = filters.DateFilter(field_name="period_end", lookup_expr="lte")
    open = filters.BooleanFilter(method="filter_open")

    class Meta:
        model = Budget
        fields = ["department", "status", "start", "end", "open"]

    def filter_open(self, qs, name, value):
        if value:
            return qs.open_budgets()
        return qs