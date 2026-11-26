"""
hr/api/urls.py
==============

Router registration for the HR module.

Register under /api/v1/hr/. Every resource gets a named prefix —
HR is a container of independent resources, so there is no empty
prefix route.
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from hr.api.views import (
    AttendanceViewSet,
    LeaveViewSet,
    PerformanceReviewViewSet,
    SalaryStructureViewSet,
)

router = DefaultRouter()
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

urlpatterns = [path("", include(router.urls))]