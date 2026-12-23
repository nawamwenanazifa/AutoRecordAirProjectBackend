"""
reports/api/urls.py
===================

Three report groups:

    /api/v1/reports/operational/...     — airtime, presenters, depts
    /api/v1/reports/financial/...       — revenue, clients, methods
    /api/v1/reports/requisitions/       — requisition reports (Requisition §10)
    /api/v1/reports/analytics/          — operational and financial analytics (§2.F)
    /api/v1/reports/receivables/        — aged debtors
    /api/v1/reports/payables/           — what the station owes
    /api/v1/reports/general-ledger/, trial-balance/, balance-sheet/ — the books
    /api/v1/reports/dashboard/          — role dashboards (cut to capabilities)
"""
from django.urls import include, path
from rest_framework.routers import SimpleRouter

from reports.api.views import (
    FinancialReportsViewSet,
    OperationalReportsViewSet,
)
from reports.api.views.ledger_views import PayablesReportView, ReceivablesReportView
from reports.api.views.accounting_views import BalanceSheetView, GeneralLedgerView, TrialBalanceView
from reports.api.views.analytics_views import AnalyticsView
from reports.api.views.dashboard_views import DashboardOverviewView
from reports.api.views.requisition_views import RequisitionReportsView
from reports.api.views.operational_views import DashboardStatsView, DashboardAnalyticsView

router = SimpleRouter()
router.register("operational", OperationalReportsViewSet, basename="report-operational")
router.register("financial", FinancialReportsViewSet, basename="report-financial")

urlpatterns = [
    path("", include(router.urls)),
    path("analytics/", AnalyticsView.as_view(), name="report-analytics"),
    path("dashboard/", DashboardOverviewView.as_view(), name="dashboard-overview"),
    path("dashboard-stats/", DashboardStatsView.as_view(), name="dashboard-stats"),
    path("requisitions/", RequisitionReportsView.as_view(), name="report-requisitions"),
    path("receivables/", ReceivablesReportView.as_view(), name="report-receivables"),
    path("payables/", PayablesReportView.as_view(), name="report-payables"),
    path("general-ledger/", GeneralLedgerView.as_view(), name="report-general-ledger"),
    path("trial-balance/", TrialBalanceView.as_view(), name="report-trial-balance"),
    path("balance-sheet/", BalanceSheetView.as_view(), name="report-balance-sheet"),
    path("dashboard-analytics/", DashboardAnalyticsView.as_view(), name="dashboard-analytics"),
]