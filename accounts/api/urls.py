"""
accounts/api/urls.py
====================

URL routing for the Accounts module.
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from accounts.api.views import (
    BranchViewSet,
    CompanyViewSet,
    DepartmentViewSet,
    MeView,
    RoleViewSet,
    UserViewSet,
)

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")
router.register("departments", DepartmentViewSet, basename="department")
router.register("roles", RoleViewSet, basename="role")
router.register("companies", CompanyViewSet, basename="company")
router.register("branches", BranchViewSet, basename="branch")

urlpatterns = [
    path("auth/login/", TokenObtainPairView.as_view(), name="token-obtain-pair"),
    path("auth/login/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("auth/me/", MeView.as_view(), name="me"),
    path("", include(router.urls)),
]