from rest_framework import permissions, viewsets

from accounts.api.serializers import RoleSerializer
from accounts.models import Role


class RoleViewSet(viewsets.ReadOnlyModelViewSet):
    """Roles are seeded via a management command, not created ad hoc
    from the API - the RBAC flags are a deliberate, reviewed set."""

    queryset = Role.objects.all()
    serializer_class = RoleSerializer
    permission_classes = [permissions.IsAuthenticated]