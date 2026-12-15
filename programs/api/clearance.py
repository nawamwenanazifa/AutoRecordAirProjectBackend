"""
programs/api/clearance.py
=========================
POST /programs/clearance/{id}/approve/  {"action": ..., "comment"/"reason": ...}

Program-level approval by the Programs Director (§2.B "Program approval
workflow").

Payment confirmation and clearance to air are NOT program-level flags:
a program is a show in the station's catalogue, and many clients book
slots on it. Payment is confirmed per invoice by Finance
(/finance/payments/{id}/confirm/), and each airtime slot is cleared
(/programs/airtime-slots/{id}/clear/) only after the three §2.E gates
pass for that slot's client. The old "confirm_payment" and "clear"
actions here set booleans that were not tied to any payment, so they
are refused with a pointer to the real endpoints.
"""
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from programs.api.permissions import CanApproveProgram
from programs.api.serializers import ProgramDetailSerializer
from programs.models import Program
from programs.services import approve_program, reject_program


class ApproveProgramView(viewsets.ViewSet):
    permission_classes = [CanApproveProgram]

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        get_object_or_404(Program, pk=pk)
        action_name = request.data.get("action")

        if action_name == "director_approve":
            program = approve_program(
                program_id=pk,
                actor=request.user,
                comment=request.data.get("comment", ""),
            )
            message = "Program approved."
        elif action_name == "reject":
            program = reject_program(
                program_id=pk,
                actor=request.user,
                reason=request.data.get("reason") or request.data.get("comment", ""),
            )
            message = "Program rejected."
        elif action_name in {"confirm_payment", "clear"}:
            return Response(
                {
                    "error": (
                        "Payment confirmation and clearance are per booking, not per program. "
                        "Confirm the client's payment in Finance > Payments, then clear the "
                        "airtime slot in Airtime."
                    ),
                    "code": "USE_SLOT_CLEARANCE",
                },
                status=status.HTTP_410_GONE,
            )
        else:
            return Response(
                {"error": "Invalid action. Use 'director_approve' or 'reject'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response({
            "message": message,
            **ProgramDetailSerializer(program, context={"request": request}).data,
        })
