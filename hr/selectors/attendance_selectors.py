"""
hr/selectors/attendance_selectors.py
====================================

Read-side helpers for Attendance. Pure functions — no writes, no
audit. Writes go through hr.services.attendance_service.
"""
from hr.models import Attendance


def list_attendance(*, filters=None):
    """Return a filtered, eager-loaded Attendance queryset.

    Accepted filter keys:
        user       — user UUID
        status     — AttendanceStatus value
        date_from  — inclusive lower bound
        date_to    — inclusive upper bound
        is_late    — bool
    """
    qs = Attendance.objects.select_related("user", "recorded_by")

    if not filters:
        return qs

    if user := filters.get("user"):
        qs = qs.for_user(user)
    if status := filters.get("status"):
        qs = qs.filter(status=status)
    if start := filters.get("date_from"):
        qs = qs.filter(date__gte=start)
    if end := filters.get("date_to"):
        qs = qs.filter(date__lte=end)
    if filters.get("is_late") in ("true", "True", True):
        qs = qs.late()

    return qs


def get_attendance(*, attendance_id):
    """Return one Attendance row with related objects preloaded, or None."""
    return (
        Attendance.objects
        .select_related("user", "recorded_by")
        .filter(pk=attendance_id)
        .first()
    )


def attendance_summary(*, user_id, start, end):
    """Aggregate counts for one user over a date range.

    Returns a dict; safe to call when the range has no rows.
    """
    qs = Attendance.objects.for_user_in_range(user_id, start, end)
    return {
        "total_days": qs.count(),
        "present": qs.present().count(),
        "absent": qs.absent().count(),
        "late": qs.late().count(),
        "on_leave": qs.on_leave().count(),
    }