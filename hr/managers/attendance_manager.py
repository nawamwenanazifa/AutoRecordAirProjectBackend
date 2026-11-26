"""
hr/managers/attendance_manager.py
=================================

Active and All-Objects managers for Attendance, chained from
AttendanceQuerySet so every custom method is available directly on
``Attendance.objects``.
"""
from core.models import ActiveManager, AllObjectsManager
from hr.querysets.attendance_qs import AttendanceQuerySet


class ActiveAttendanceManager(ActiveManager.from_queryset(AttendanceQuerySet)):
    """Default manager — hides soft-deleted rows."""


class AllAttendanceManager(AllObjectsManager.from_queryset(AttendanceQuerySet)):
    """Unfiltered manager — includes soft-deleted rows. Admin/audit only."""