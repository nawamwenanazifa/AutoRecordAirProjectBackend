"""
hr/api/views/attendance_views.py
================================

Attendance endpoints. No delete — attendance rows are operational
records; a mistake is corrected via update_attendance, not removal.

Row visibility:
    - Holders of hr.view_attendance (HR, Station Manager, Director,
      Admin by default): see all attendance records and the board.
    - Everyone else: sees only their own.

Signing in clocks staff in and signing out clocks them out (see
accounts/api/views/auth_views.py). The endpoints below are for someone
who is still signed in from an earlier day, and for HR.

Self-service (every signed-in staff member):
    GET  /hr/attendance/today/      my clock-in state for today
    POST /hr/attendance/clock-in/   clock in now (server time)
    POST /hr/attendance/clock-out/  clock out now (server time)
Management:
    GET  /hr/attendance/board/?date=YYYY-MM-DD   everyone's day at a glance
"""
from datetime import date as date_cls

from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import User
from core.constants.roles import ADMIN, DIRECTOR, HR_OFFICER, STATION_MANAGER
from hr.api.filters import AttendanceFilter
from core.access import user_has_capability
from core.exceptions import NotFound as AppNotFound
from core.exceptions import PermissionDenied as AppPermissionDenied
from hr.api.permissions import CanRecordAttendance, CanViewAttendance
from hr.api.serializers import (
    AttendanceCreateSerializer,
    AttendanceDetailSerializer,
    AttendanceListSerializer,
    AttendanceUpdateSerializer,
)
from hr.models import Attendance
from hr.selectors import attendance_board, get_attendance, list_attendance
from hr.services import clock_in, clock_out, open_shift, record_attendance, update_attendance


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
        if not user_has_capability(self.request.user, "hr.view_attendance"):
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
        if self.action == "board":
            return [CanViewAttendance()]
        return [IsAuthenticated()]

    # --- Self-service clock-in -------------------------------------------

    def _today_payload(self, request, closed=None):
        today = timezone.localdate()
        shift = open_shift(request.user)
        record = shift or closed or Attendance.objects.filter(user=request.user, date=today).first()
        if shift is not None:
            state = "in"
        elif record is None or record.date != today:
            state = "not_in"
        elif record.status in ("on_leave", "holiday"):
            state = "on_leave"
        elif record.check_in and record.check_out:
            state = "out"
        else:
            state = "not_in"
        return {
            "date": str(today),
            "server_time": timezone.localtime().strftime("%H:%M"),
            "state": state,
            "record": AttendanceDetailSerializer(record).data if record else None,
        }

    @action(detail=False, methods=["get"])
    def today(self, request):
        """GET /hr/attendance/today/ — am I clocked in?"""
        return Response(self._today_payload(request))

    def _clock_target(self, request):
        """The caller, or — for HR (hr.record_attendance) — the employee
        named in ``user``, e.g. staff who have no system login."""
        target_id = request.data.get("user")
        if target_id in (None, "", request.user.pk, str(request.user.pk)):
            return request.user, None
        if not user_has_capability(request.user, "hr.record_attendance"):
            raise AppPermissionDenied(message="Only HR can clock in someone else.")
        target = User.objects.filter(pk=target_id, is_active=True, is_active_staff=True).first()
        if target is None:
            raise AppNotFound(message="Employee not found.")
        return target, request.user

    def _clocked_payload(self, request, target, att):
        if target.pk == request.user.pk:
            return self._today_payload(request, closed=att)
        return {"user": target.pk, "record": AttendanceDetailSerializer(att).data}

    @action(detail=False, methods=["post"], url_path="clock-in")
    def clock_in(self, request):
        """POST /hr/attendance/clock-in/ {"notes": "...", "user"?: id} — clock in now.
        ``user`` lets HR clock in an employee who has no login."""
        target, actor = self._clock_target(request)
        att = clock_in(user=target, actor=actor, notes=str(request.data.get("notes", "") or "")[:500])
        return Response(self._clocked_payload(request, target, att), status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"], url_path="clock-out")
    def clock_out(self, request):
        """POST /hr/attendance/clock-out/ {"notes": "...", "user"?: id} — clock out now."""
        target, actor = self._clock_target(request)
        att = clock_out(user=target, actor=actor, notes=str(request.data.get("notes", "") or "")[:500])
        return Response(self._clocked_payload(request, target, att))

    @action(detail=False, methods=["get"])
    def board(self, request):
        """GET /hr/attendance/board/?date=YYYY-MM-DD — every active staff
        member's attendance for the day (default today)."""
        raw = request.query_params.get("date")
        try:
            day = date_cls.fromisoformat(raw) if raw else timezone.localdate()
        except ValueError:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "date must be YYYY-MM-DD."}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(attendance_board(day=day))

    @action(detail=False, methods=["post"])
    def record(self, request):
        """POST /hr/attendance/record/ — file an attendance row.

        Reception may file on behalf of a walk-in staff member by
        supplying `user`. If omitted, the row is for the caller.
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        target_user = data["user"]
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