"""
accounts/api/views/role_views.py
=================================
Role management with editable permissions (Director/Admin only).
"""
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from accounts.api.serializers import RoleSerializer
from accounts.models import Role
from core.services.audit import record_audit_log


class RoleViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Roles are seeded via a management command, not created ad hoc
    from the API — the RBAC flags are a deliberate, reviewed set.
    
    However, Directors/Admins can update the permission flags on existing roles.
    """
    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=True, methods=["patch"], url_path="update_permissions")
    def update_permissions(self, request, pk=None):
        """PATCH /api/v1/accounts/roles/{id}/update_permissions/"""
        # Only Director/Admin can edit role permissions
        if not (request.user.is_superuser or request.user.active_role_slugs & {"director", "admin"}):
            return Response(
                {"error": "Only Directors and Admins can edit role permissions."}, 
                status=403
            )
        
        role = self.get_object()
        allowed_fields = [
            "can_view", "can_create", "can_update", 
            "can_approve", "can_delete", "can_report"
        ]
        for field in allowed_fields:
            if field in request.data:
                setattr(role, field, request.data[field])
        role.save()
        record_audit_log(
            actor=request.user,
            action="role.permissions_updated",
            entity="accounts.Role",
            entity_id=role.pk,
            extra={f: request.data[f] for f in allowed_fields if f in request.data},
        )
        return Response({"message": f"Permissions updated for {role.name}"})