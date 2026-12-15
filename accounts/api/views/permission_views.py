"""
accounts/api/views/permission_views.py
======================================
API for System Admins to manage granular user permissions.
"""
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from core.constants.roles.role_groups import SYSTEM_ADMINS
from core.permissions import RoleRequired
from core.services.audit import record_audit_log
from django.contrib.auth import get_user_model
from django.db import transaction
from accounts.models import UserPermission
from accounts.constants.permissions import ALL_PERMISSION_CODES


class UserPermissionViewSet(viewsets.ViewSet):
    """Only the Director and Admin may read or change permission overrides."""

    def get_permissions(self):
        if self.action == "catalog":
            return [IsAuthenticated()]
        return [RoleRequired(SYSTEM_ADMINS)()]

    def list(self, request):
        """GET /api/v1/accounts/permissions/ — List all overrides."""
        perms = UserPermission.objects.filter(is_deleted=False).select_related("user")
        data = [{
            "id": p.id,
            "user_id": p.user_id,
            "username": p.user.username,
            "permission_code": p.permission_code,
            "granted": p.granted,
        } for p in perms]
        return Response(data)

    @action(detail=False, methods=["post"])
    def toggle(self, request):
        """POST /api/v1/accounts/permissions/toggle/ — Grant or revoke a permission."""
        user_id = request.data.get("user_id")
        permission_code = request.data.get("permission_code")
        granted = request.data.get("granted", True)
        if isinstance(granted, str):
            granted = granted.strip().lower() in {"1", "true", "yes", "on"}
        granted = bool(granted)

        if permission_code not in ALL_PERMISSION_CODES:
            return Response({"error": "Invalid permission code."}, status=400)
        target = get_user_model().objects.filter(pk=user_id).first()
        if target is None:
            return Response({"error": "User not found."}, status=404)
        if target.pk == request.user.pk:
            return Response({"error": "You cannot change your own permissions."}, status=403)

        with transaction.atomic():
            perm, created = UserPermission.objects.update_or_create(
                user=target,
                permission_code=permission_code,
                is_deleted=False,
                defaults={"granted": granted, "granted_by": request.user},
            )
            record_audit_log(
                actor=request.user,
                action="user_permission.granted" if granted else "user_permission.revoked",
                entity="accounts.User",
                entity_id=target.pk,
                extra={"permission_code": permission_code},
            )
        return Response({"message": "Permission updated.", "id": perm.id})

    @action(detail=False, methods=["get"], url_path="user/(?P<user_id>[^/.]+)")
    def user_permissions(self, request, user_id=None):
        """GET /api/v1/accounts/permissions/user/{id}/ — Get all permissions for a user."""
        perms = UserPermission.objects.filter(user_id=user_id, is_deleted=False)
        data = [{"permission_code": p.permission_code, "granted": p.granted} for p in perms]
        return Response(data)

    @action(detail=False, methods=["get"])
    def catalog(self, request):
        """GET /api/v1/accounts/permissions/catalog/ — List all available permission codes."""
        return Response(ALL_PERMISSION_CODES)