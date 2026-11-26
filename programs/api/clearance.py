from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import get_object_or_404

from core.constants.choices import ApprovalStatus
from core.constants.roles.roles import (
    ACCOUNTANT,
    DIRECTOR,
    FINANCE,
    PROGRAMS_DIRECTOR,
    STATION_MANAGER,
)
from programs.api.serializers import ProgramDetailSerializer
from programs.models import Program
from programs.services import approve_program


_ACTION_ROLES = {
    "confirm_payment": frozenset({FINANCE, ACCOUNTANT, STATION_MANAGER, DIRECTOR}),
    "director_approve": frozenset({PROGRAMS_DIRECTOR, DIRECTOR}),
    "clear": frozenset({PROGRAMS_DIRECTOR, DIRECTOR, STATION_MANAGER}),
}


class ClearanceActionPermission(permissions.BasePermission):
    def has_permission(self, request, view):
        allowed_roles = _ACTION_ROLES.get(request.data.get("action"))
        if allowed_roles is None:
            return True
        return bool(
            getattr(request.user, "active_role_slugs", frozenset()) & allowed_roles
        )


class ApproveProgramView(viewsets.ViewSet):
    permission_classes = [permissions.IsAuthenticated, ClearanceActionPermission]

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        program = get_object_or_404(Program, pk=pk)
        action_name = request.data.get("action")

        if action_name == "confirm_payment":
            if program.payment_confirmed:
                return Response(
                    {"error": "Payment confirmation already done."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            program.payment_confirmed = True
            program.updated_by = request.user
            program.save(update_fields=["payment_confirmed", "updated_by", "updated_at"])
            message = "Payment confirmed."

        elif action_name == "director_approve":
            if not program.payment_confirmed:
                return Response(
                    {"error": "Payment must be confirmed before program approval."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if program.approval_status == ApprovalStatus.APPROVED:
                return Response(
                    {"error": "Program approval already done."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            program = approve_program(
                program_id=pk,
                actor=request.user,
                comment=request.data.get("comment", ""),
            )
            message = "Program approved."

        elif action_name == "clear":
            if program.approval_status != ApprovalStatus.APPROVED:
                return Response(
                    {"error": "Program must be approved before it can be cleared."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if program.is_cleared:
                return Response(
                    {"error": "Program clearance already done."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            program.is_cleared = True
            program.updated_by = request.user
            program.save(update_fields=["is_cleared", "updated_by", "updated_at"])
            message = "Program cleared to air."

        else:
            return Response(
                {"error": "Invalid action."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response({
            "message": message,
            **ProgramDetailSerializer(
                program, context={"request": request}
            ).data,
        })
