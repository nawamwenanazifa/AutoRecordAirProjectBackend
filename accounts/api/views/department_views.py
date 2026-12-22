from django.db.models import Count, Q
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from accounts.api.serializers import DepartmentDirectorySerializer
from accounts.models import Department
from core.permissions import Capability


class DepartmentViewSet(viewsets.ModelViewSet):
    """Everyone may read the department list (forms need it); only the
    Director and Admin may change the structure (§3, §4)."""
    queryset = Department.objects.select_related("head").annotate(
        staff_count=Count("staff", filter=Q(staff__is_active_staff=True)),
    ).order_by("name")
    serializer_class = DepartmentDirectorySerializer

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [IsAuthenticated()]
        return [Capability("system.manage_departments")()]
