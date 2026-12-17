"""
hr/api/urls.py
==============

Router registration for the HR module.

Register under /api/v1/hr/. Every resource gets a named prefix —
HR is a container of independent resources, so there is no empty
prefix route.
"""
from django.urls import include, path
from rest_framework.routers import SimpleRouter

from hr.api.views import (
    AttendanceViewSet,
    LeaveViewSet,
    PerformanceReviewViewSet,
    SalaryStructureViewSet,
)
from hr.api.views.welfare_views import (
    EmployeeTypeViewSet,
    HRSettingsView,
    PayeBandViewSet,
    PayrollViewSet,
)

router = SimpleRouter()
router.register("attendance", AttendanceViewSet, basename="hr-attendance")
router.register("leaves", LeaveViewSet, basename="hr-leave")
router.register(
    "performance-reviews",
    PerformanceReviewViewSet,
    basename="hr-performance-review",
)
router.register(
    "salary-structures",
    SalaryStructureViewSet,
    basename="hr-salary-structure",
)

router.register("employee-types", EmployeeTypeViewSet, basename="hr-employee-type")
router.register("paye-bands", PayeBandViewSet, basename="hr-paye-band")
router.register("payroll", PayrollViewSet, basename="hr-payroll")

urlpatterns = [
    path("settings/", HRSettingsView.as_view(), name="hr-settings"),
    path("", include(router.urls)),
]