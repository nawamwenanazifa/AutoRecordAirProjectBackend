"""
hr/api/views/attendance_views.py
================================

Attendance endpoints. No delete — attendance rows are operational
records; a mistake is corrected via update_attendance, not removal.

Row visibility:
    - Full-HR roles (hr_officer, station_manager, director, admin):
      see all attendance records.
    - Everyone else: sees only their own.
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import User
from core.constants.roles import ADMIN, DIRECTOR, HR_OFFICER, STATION_MANAGER
from hr.api.filters import AttendanceFilter
from hr.api.permissions import CanRecordAttendance
from hr.api.serializers import (
    AttendanceCreateSerializer,
    AttendanceDetailSerializer,
    AttendanceListSerializer,
    AttendanceUpdateSerializer,
)
from hr.models import Attendance
from hr.selectors import get_attendance, list_attendance
from hr.services import record_attendance, update_attendance


# --- Row-visibility helper ---------------------------------------------------
# Roles that see every staff member's HR records. Everyone else sees
# only their own. Kept module-level so tests can exercise it directly.
HR_FULL_VISIBILITY_ROLES = frozenset({HR_OFFICER, STATION_MANAGER, DIRECTOR, ADMIN})


def _has_full_hr_visibility(user):
    return bool(
        getattr(user, "active_role_slugs", frozenset()) & HR_FULL_VISIBILITY_ROLES
    )


class AttendanceViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only at the HTTP-verb level; creates/updates go through
    explicit actions that call the service layer."""
    queryset = Attendance.objects.all()
    permission_classes = [IsAuthenticated]
    filterset_class = AttendanceFilter

    def get_queryset(self):
        qs = list_attendance(filters=self.request.query_params)
        if not _has_full_hr_visibility(self.request.user):
            qs = qs.for_user(self.request.user.pk)
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return AttendanceListSerializer
        if self.action == "record":
            return AttendanceCreateSerializer
        if self.action == "edit":
            return AttendanceUpdateSerializer
        return AttendanceDetailSerializer

    def get_permissions(self):
        if self.action in {"record", "edit"}:
            return [CanRecordAttendance()]
        return [IsAuthenticated()]

    @action(detail=False, methods=["post"])
    def record(self, request):
        """POST /hr/attendance/record/ — file an attendance row.

        Reception may file on behalf of a walk-in staff member by
        supplying `user`. If omitted, the row is for the caller.
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        target_user = User.objects.get(pk=data["user"])
        att = record_attendance(
            user=target_user,
            date=data["date"],
            status=data.get("status", "present"),
            check_in=data.get("check_in"),
            check_out=data.get("check_out"),
            notes=data.get("notes", ""),
            actor=request.user,
        )
        return Response(
            AttendanceDetailSerializer(att, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["patch"])
    def edit(self, request, pk=None):
        """PATCH /hr/attendance/{id}/edit/ — update an attendance row."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        att = update_attendance(
            attendance_id=pk,
            actor=request.user,
            **serializer.validated_data,
        )
        return Response(AttendanceDetailSerializer(att).data)