from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from accounts.api.serializers import DepartmentSerializer
from accounts.models import Department
from core.constants.roles.role_groups import SYSTEM_ADMINS
from core.permissions import RoleRequired


class DepartmentViewSet(viewsets.ModelViewSet):
    """Everyone may read the department list (forms need it); only the
    Director and Admin may change the structure (§3, §4)."""
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [IsAuthenticated()]
        return [RoleRequired(SYSTEM_ADMINS)()]
