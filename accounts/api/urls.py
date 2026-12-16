"""
accounts/api/urls.py
====================

URL routing for the Accounts module.
"""
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenBlacklistView, TokenObtainPairView, TokenRefreshView

from accounts.api.views import (
    BranchViewSet,
    CompanyViewSet,
    DepartmentViewSet,
    MeView,
    RoleViewSet,
    UserViewSet,
)
from accounts.api.views.permission_views import UserPermissionViewSet

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")
router.register("departments", DepartmentViewSet, basename="department")
router.register("roles", RoleViewSet, basename="role")
router.register("companies", CompanyViewSet, basename="company")
router.register("branches", BranchViewSet, basename="branch")

urlpatterns = [
    path("auth/login/", TokenObtainPairView.as_view(), name="token-obtain-pair"),
    path("auth/login/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    # POST {"refresh": "..."} — revokes the refresh token on sign-out.
    path("auth/logout/", TokenBlacklistView.as_view(), name="token-blacklist"),
    path("auth/me/", MeView.as_view(), name="me"),
    
    # Granular Permissions
    path("permissions/", UserPermissionViewSet.as_view({"get": "list"})),
    path("permissions/toggle/", UserPermissionViewSet.as_view({"post": "toggle"})),
    path("permissions/user/<int:user_id>/", UserPermissionViewSet.as_view({"get": "user_permissions"})),
    path("permissions/catalog/", UserPermissionViewSet.as_view({"get": "catalog"})),
    path("permissions/roles/", UserPermissionViewSet.as_view({"get": "roles"})),
    path("permissions/roles/toggle/", UserPermissionViewSet.as_view({"post": "role_toggle"})),
    
    path("", include(router.urls)),
]