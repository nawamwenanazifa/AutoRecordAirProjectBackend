"""
finance/api/urls.py
===================

Router registration for the Payment & Finance module.
"""
from django.urls import include, path
from rest_framework.routers import SimpleRouter
from finance.api.views.petty_cash_views import PettyCashFundViewSet

from finance.api.views import (
    BudgetViewSet,
    ExpenseViewSet,
    InvoiceViewSet,
    PaymentViewSet,
)
from finance.api.views.cash_handover_views import CashHandoverViewSet, CollectionsView
from finance.api.views.journal_views import JournalEntryViewSet, LedgerAccountsView
from finance.api.views.purchase_order_views import PurchaseOrderViewSet
from finance.api.views.refund_views import RefundViewSet
from finance.api.views.report_views import (
    CashbookView,
    ClientLedgerView,
    IncomeStatementView,
    ExpenseSummaryView,
    IncomeBreakdownView,
)

router = SimpleRouter()
router.register("invoices", InvoiceViewSet, basename="finance-invoice")
router.register("payments", PaymentViewSet, basename="finance-payment")
router.register("expenses", ExpenseViewSet, basename="finance-expense")
router.register("budgets", BudgetViewSet, basename="finance-budget")
router.register("purchase-orders", PurchaseOrderViewSet, basename="finance-po")
router.register("refunds", RefundViewSet, basename="finance-refund")
router.register("cash-handovers", CashHandoverViewSet, basename="finance-cash-handover")
router.register("journals", JournalEntryViewSet, basename="finance-journal")
router.register("petty-cash-funds", PettyCashFundViewSet, basename="finance-petty-cash")


urlpatterns = [
    path("", include(router.urls)),
    path("ledger-accounts/", LedgerAccountsView.as_view()),
    path("collections/", CollectionsView.as_view()),
    path("reports/cashbook/", CashbookView.as_view()),
    path("reports/client-ledger/<uuid:client_id>/", ClientLedgerView.as_view()),
    path("reports/income-statement/", IncomeStatementView.as_view()),
    path("reports/expense-summary/", ExpenseSummaryView.as_view()),
    path("reports/income-breakdown/", IncomeBreakdownView.as_view()),
]