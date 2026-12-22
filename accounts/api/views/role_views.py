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
from core.constants.roles import CLIENT


class RoleViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Roles are seeded via a management command, not created ad hoc
    from the API — the RBAC flags are a deliberate, reviewed set.
    
    What each role may do is edited in Settings via /permissions/roles/.
    """
    # Staff roles only; client logins are made on the client's page.
    queryset = Role.objects.exclude(name=CLIENT)
    serializer_class = RoleSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=True, methods=["patch"], url_path="update_permissions")
    def update_permissions(self, request, pk=None):
        """Retired. The old view/create/approve flags were never what the API
        checked. Role access is now edited per capability."""
        return Response(
            {
                "error": "Role access is edited per permission now. "
                         "Use POST /api/v1/permissions/roles/toggle/.",
                "code": "USE_PERMISSIONS_ROLES_TOGGLE",
            },
            status=410,
        )
