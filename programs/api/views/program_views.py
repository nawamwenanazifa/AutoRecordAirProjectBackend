"""
programs/api/views/program_views.py
===================================

Program CRUD + approval workflow (§2.B).

Approval actions (approve / reject) call the service layer, which
enforces the state-transition rules and writes the audit trail.
"""
from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.access import user_has_capability
from programs.api.filters import ProgramFilter
from programs.api.permissions import (
    CanApproveProgram,
    CanCreateProgram,
    CanDeleteProgram,
    CanUpdateProgram,
)
from programs.api.serializers import (
    ProgramApprovalActionSerializer,
    ProgramDetailSerializer,
    ProgramListSerializer,
)
from programs.models import Program
from programs.selectors import list_programs
from programs.services import approve_program, reject_program
from programs.services.program_service import audit_program_updated


class ProgramViewSet(viewsets.ModelViewSet):
    queryset = Program.objects.all()
    permission_classes = [IsAuthenticated]
    filterset_class = ProgramFilter

    def get_queryset(self):
        programs = list_programs(filters=self.request.query_params)
        if not user_has_capability(self.request.user, "program.view_all"):
            programs = programs.presented_by(self.request.user)
        return programs

    def get_serializer_class(self):
        if self.action == "list":
            return ProgramListSerializer
        if self.action in {"approve", "reject"}:
            return ProgramApprovalActionSerializer
        return ProgramDetailSerializer

    def get_permissions(self):
        if self.action == "create":
            return [CanCreateProgram()]
        if self.action in {"update", "partial_update"}:
            return [CanUpdateProgram()]
        if self.action == "destroy":
            return [CanDeleteProgram()]
        if self.action in {"approve", "reject"}:
            return [CanApproveProgram()]
        return [IsAuthenticated()]

    @transaction.atomic
    def perform_update(self, serializer):
        before = {field: getattr(serializer.instance, field) for field in serializer.validated_data}
        audit_program_updated(program=serializer.save(), before=before, actor=self.request.user)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        """POST /programs/{id}/approve/ — Programs Director only."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        program = approve_program(
            program_id=pk,
            actor=request.user,
            comment=serializer.validated_data.get("comment", ""),
        )
        return Response(
            ProgramDetailSerializer(program, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        """POST /programs/{id}/reject/ — Programs Director only."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        program = reject_program(
            program_id=pk,
            actor=request.user,
            reason=serializer.validated_data.get("reason", ""),
        )
        return Response(
            ProgramDetailSerializer(program, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )