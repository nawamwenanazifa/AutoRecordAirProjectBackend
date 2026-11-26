"""
finance/api/urls.py
===================

Router registration for the Payment & Finance module.

Every resource gets a named prefix — Finance is a container of
independent resources, so there is no empty-prefix route.
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from finance.api.views import (
    BudgetViewSet,
    ExpenseViewSet,
    InvoiceViewSet,
    PaymentViewSet,
)
from finance.api.views.purchase_order_views import PurchaseOrderViewSet, StationInfoView
from finance.api.views.report_views import (
    CashbookView, 
    ClientLedgerView, 
    IncomeStatementView,
    ExpenseSummaryView,
    IncomeBreakdownView,  # <-- ADDED
)

router = DefaultRouter()
router.register("invoices", InvoiceViewSet, basename="finance-invoice")
router.register("payments", PaymentViewSet, basename="finance-payment")
router.register("expenses", ExpenseViewSet, basename="finance-expense")
router.register("budgets", BudgetViewSet, basename="finance-budget")
router.register("purchase-orders", PurchaseOrderViewSet, basename="finance-po")

urlpatterns = [
    path("", include(router.urls)),
    path("station-info/", StationInfoView.as_view()),
    path("reports/cashbook/", CashbookView.as_view()),
    path("reports/client-ledger/<uuid:client_id>/", ClientLedgerView.as_view()),
    path("reports/income-statement/", IncomeStatementView.as_view()),
    path("reports/expense-summary/", ExpenseSummaryView.as_view()),
    path("reports/income-breakdown/", IncomeBreakdownView.as_view()),  # <-- ADDED
]
