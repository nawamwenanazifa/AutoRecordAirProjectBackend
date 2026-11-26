"""
reports/api/urls.py
===================

Three report groups:

    /api/v1/reports/operational/...     — airtime, presenters, depts
    /api/v1/reports/financial/...       — revenue, clients, methods
    /api/v1/reports/requisitions/...    — workflow metrics
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from reports.api.views import (
    FinancialReportsViewSet,
    OperationalReportsViewSet,
    RequisitionReportsViewSet,
)

router = DefaultRouter()
router.register("operational", OperationalReportsViewSet, basename="report-operational")
router.register("financial", FinancialReportsViewSet, basename="report-financial")
router.register("requisitions", RequisitionReportsViewSet, basename="report-requisition")

urlpatterns = [path("", include(router.urls))]