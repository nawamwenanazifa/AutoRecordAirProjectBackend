"""
reports/api/urls.py
===================

Three report groups:

    /api/v1/reports/operational/...     — airtime, presenters, depts
    /api/v1/reports/financial/...       — revenue, clients, methods
    /api/v1/reports/requisitions/...    — workflow metrics
    /api/v1/reports/receivables/        — aged debtors
    /api/v1/reports/payables/           — what the station owes
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from reports.api.views import (
    FinancialReportsViewSet,
    OperationalReportsViewSet,
    RequisitionReportsViewSet,
)
from reports.api.views.ledger_views import PayablesReportView, ReceivablesReportView
from reports.api.views.operational_views import DashboardStatsView, DashboardAnalyticsView

router = DefaultRouter()
router.register("operational", OperationalReportsViewSet, basename="report-operational")
router.register("financial", FinancialReportsViewSet, basename="report-financial")
router.register("requisitions", RequisitionReportsViewSet, basename="report-requisition")

urlpatterns = [
    path("", include(router.urls)),
    path("dashboard-stats/", DashboardStatsView.as_view(), name="dashboard-stats"),
    path("receivables/", ReceivablesReportView.as_view(), name="report-receivables"),
    path("payables/", PayablesReportView.as_view(), name="report-payables"),
    path("dashboard-analytics/", DashboardAnalyticsView.as_view(), name="dashboard-analytics"),
]