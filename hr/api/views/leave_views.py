"""
hr/api/views/leave_views.py
===========================

Leave request endpoints. No delete — a leave that shouldn't be
approved is rejected or cancelled, never removed. The audit trail
requires the request to remain visible.

Row visibility:
    - Full-HR roles: see all leaves.
    - Everyone else: sees only their own.

Workflow actions:
    - approve   — HR/manager tier; service refuses self-approval
    - reject    — HR/manager tier; service refuses self-approval
    - cancel    — the requestor only; service enforces
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import User
from hr.api.filters import LeaveFilter
from hr.api.permissions import CanApproveLeave
from hr.api.serializers import (
    LeaveCreateSerializer,
    LeaveDecisionActionSerializer,
    LeaveDetailSerializer,
    LeaveListSerializer,
)
from hr.models import Leave
from hr.selectors import list_leaves
from hr.services import approve_leave, cancel_leave, create_leave_request, reject_leave

from hr.api.views.attendance_views import _has_full_hr_visibility


class LeaveViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Leave.objects.all()
    permission_classes = [IsAuthenticated]
    filterset_class = LeaveFilter

    def get_queryset(self):
        qs = list_leaves(filters=self.request.query_params)
        if not _has_full_hr_visibility(self.request.user):
            qs = qs.for_user(self.request.user.pk)
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return LeaveListSerializer
        if self.action == "request_leave":
            return LeaveCreateSerializer
        if self.action in {"approve", "reject", "cancel"}:
            return LeaveDecisionActionSerializer
        return LeaveDetailSerializer

    def get_permissions(self):
        if self.action in {"approve", "reject"}:
            return [CanApproveLeave()]
        return [IsAuthenticated()]

    @action(detail=False, methods=["post"], url_path="request")
    def request_leave(self, request):
        """POST /hr/leaves/request/ — submit a leave request.

        By default, for the caller. HR Officer may pass `user` to file
        on behalf of another staff member.
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        target_user_id = request.data.get("user", request.user.pk)
        target_user = User.objects.get(pk=target_user_id)

        leave = create_leave_request(
            user=target_user,
            leave_type=data["leave_type"],
            start_date=data["start_date"],
            end_date=data["end_date"],
            reason=data["reason"],
            actor=request.user,
        )
        return Response(
            LeaveDetailSerializer(leave, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        leave = approve_leave(
            leave_id=pk,
            actor=request.user,
            decision_reason=serializer.validated_data.get("reason", ""),
        )
        return Response(LeaveDetailSerializer(leave).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        leave = reject_leave(
            leave_id=pk,
            actor=request.user,
            reason=serializer.validated_data.get("reason", ""),
        )
        return Response(LeaveDetailSerializer(leave).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        leave = cancel_leave(
            leave_id=pk,
            actor=request.user,
            reason=serializer.validated_data.get("reason", ""),
        )
        return Response(LeaveDetailSerializer(leave).data)