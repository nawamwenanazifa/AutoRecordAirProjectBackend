"""
accounts/api/urls.py
====================

URL routing for the Accounts module.
"""
from django.urls import include, path
from rest_framework.routers import SimpleRouter

from accounts.api.views import (
    BranchViewSet,
    CompanyViewSet,
    DepartmentViewSet,
    MeView,
    RoleViewSet,
    UserViewSet,
)
from accounts.api.views.auth_views import (
    LoginView,
    LogoutView,
    PasswordChangeView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    RefreshView,
)
from accounts.api.views.permission_views import UserPermissionViewSet

# SimpleRouter: no browsable API root listing every endpoint.
router = SimpleRouter()
router.register("users", UserViewSet, basename="user")
router.register("departments", DepartmentViewSet, basename="department")
router.register("roles", RoleViewSet, basename="role")
router.register("companies", CompanyViewSet, basename="company")
router.register("branches", BranchViewSet, basename="branch")

urlpatterns = [
    path("auth/login/", LoginView.as_view(), name="token-obtain-pair"),
    path("auth/login/refresh/", RefreshView.as_view(), name="token-refresh"),
    # POST {"refresh": "..."} — revokes the refresh token on sign-out.
    path("auth/logout/", LogoutView.as_view(), name="token-blacklist"),
    path("auth/me/", MeView.as_view(), name="me"),
    path("auth/password/reset/", PasswordResetRequestView.as_view(), name="password-reset"),
    path("auth/password/reset/confirm/", PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    path("auth/password/change/", PasswordChangeView.as_view(), name="password-change"),
    
    # Granular Permissions
    path("permissions/", UserPermissionViewSet.as_view({"get": "list"})),
    path("permissions/toggle/", UserPermissionViewSet.as_view({"post": "toggle"})),
    path("permissions/user/<int:user_id>/", UserPermissionViewSet.as_view({"get": "user_permissions"})),
    path("permissions/catalog/", UserPermissionViewSet.as_view({"get": "catalog"})),
    path("permissions/roles/", UserPermissionViewSet.as_view({"get": "roles"})),
    path("permissions/roles/toggle/", UserPermissionViewSet.as_view({"post": "role_toggle"})),
    
    path("", include(router.urls)),
]