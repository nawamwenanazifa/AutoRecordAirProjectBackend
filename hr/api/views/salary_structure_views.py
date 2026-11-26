"""
hr/api/views/salary_structure_views.py
======================================

Salary endpoints. Restricted: every action is gated by CanViewSalary
or CanManageSalary. No delete — historical structures are preserved
by superseding, never removed.
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.models import User
from hr.api.filters import SalaryStructureFilter
from hr.api.permissions import CanManageSalary, CanViewSalary
from hr.api.serializers import (
    SalaryStructureCreateSerializer,
    SalaryStructureDetailSerializer,
    SalaryStructureListSerializer,
    SalaryStructureUpdateSerializer,
)
from hr.models import SalaryStructure
from hr.selectors import list_structures
from hr.services import create_structure, update_active_structure


class SalaryStructureViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = SalaryStructure.objects.all()
    filterset_class = SalaryStructureFilter

    def get_queryset(self):
        return list_structures(filters=self.request.query_params)

    def get_serializer_class(self):
        if self.action == "list":
            return SalaryStructureListSerializer
        if self.action == "create_for_user":
            return SalaryStructureCreateSerializer
        if self.action == "edit":
            return SalaryStructureUpdateSerializer
        return SalaryStructureDetailSerializer

    def get_permissions(self):
        if self.action in {"create_for_user", "edit"}:
            return [CanManageSalary()]
        return [CanViewSalary()]

    @action(detail=False, methods=["post"], url_path="create")
    def create_for_user(self, request):
        """POST /hr/salary-structures/create/ — set pay terms for a user.

        Automatically supersedes the user's current active structure.
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        target_user = User.objects.get(pk=data.pop("user"))
        structure = create_structure(
            user=target_user,
            actor=request.user,
            **data,
        )
        return Response(
            SalaryStructureDetailSerializer(structure).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["patch"])
    def edit(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        structure = update_active_structure(
            structure_id=pk,
            actor=request.user,
            **serializer.validated_data,
        )
        return Response(SalaryStructureDetailSerializer(structure).data)