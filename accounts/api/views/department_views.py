from rest_framework import permissions, viewsets

from accounts.api.serializers import DepartmentSerializer
from accounts.models import Department


class DepartmentViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer
    permission_classes = [permissions.IsAuthenticated]