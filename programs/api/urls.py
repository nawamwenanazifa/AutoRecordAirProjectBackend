from django.urls import include, path
from rest_framework.routers import DefaultRouter

from programs.api.cashier_stats import CashierStatsView
from programs.api.clearance import ApproveProgramView
from programs.api.reports import FinancialReportsView
from programs.api.views import (
    AirtimeSlotViewSet,
    PresenterAssignmentViewSet,
    ProgramCategoryViewSet,
    ProgramViewSet,
    ShowLogViewSet,
)

router = DefaultRouter()
router.register("categories", ProgramCategoryViewSet, basename="program-category")
router.register("presenter-assignments", PresenterAssignmentViewSet, basename="presenter-assignment")
router.register("airtime-slots", AirtimeSlotViewSet, basename="airtime-slot")
router.register("show-logs", ShowLogViewSet, basename="show-log")
router.register("clearance", ApproveProgramView, basename="program-clearance")
router.register("", ProgramViewSet, basename="program")

urlpatterns = [
    path("reports/cashier-stats/", CashierStatsView.as_view(), name="cashier-stats"),
    path("", include(router.urls)),
    path("reports/financial-summary/", FinancialReportsView.as_view(), name="financial-summary"),
]