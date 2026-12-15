"""
accounts/api/views/permission_views.py
======================================
API for System Admins to manage granular user permissions.
"""
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth import get_user_model
from accounts.models import UserPermission
from accounts.constants.permissions import ALL_PERMISSION_CODES


class UserPermissionViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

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

        if permission_code not in ALL_PERMISSION_CODES:
            return Response({"error": "Invalid permission code."}, status=400)

        perm, created = UserPermission.objects.update_or_create(
            user_id=user_id,
            permission_code=permission_code,
            defaults={"granted": granted, "granted_by": request.user, "is_deleted": False}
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