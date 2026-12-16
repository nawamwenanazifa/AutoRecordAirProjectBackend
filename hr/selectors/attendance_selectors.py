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


def attendance_board(*, day):
    """Every active staff member's attendance on ``day``.

    Staff with no row yet show as ``not_in`` (not clocked in). Returns
    {"date", "summary": {...counts}, "rows": [...]} ready for the API.
    """
    from django.contrib.auth import get_user_model

    from hr.constants import AttendanceStatus

    User = get_user_model()
    staff = (
        User.objects.filter(is_active=True, is_active_staff=True)
        .exclude(role__name="client")
        .select_related("role", "department")
        .order_by("first_name", "last_name", "username")
    )
    by_user = {a.user_id: a for a in Attendance.objects.filter(date=day)}

    rows = []
    summary = {"staff": 0, "in": 0, "out": 0, "late": 0, "on_leave": 0, "absent": 0, "not_in": 0}
    for u in staff:
        att = by_user.get(u.pk)
        if att is None:
            state = "not_in"
        elif att.status in (AttendanceStatus.ON_LEAVE, AttendanceStatus.HOLIDAY):
            state = "on_leave"
        elif att.check_in and not att.check_out:
            state = "in"
        elif att.check_in and att.check_out:
            state = "out"
        elif att.status == AttendanceStatus.ABSENT:
            state = "absent"
        else:
            state = "not_in"
        summary["staff"] += 1
        summary[state] += 1
        if att is not None and att.is_late:
            summary["late"] += 1
        rows.append({
            "user": u.pk,
            "name": u.get_full_name() or u.username,
            "role": getattr(u.role, "name", "") or "",
            "role_display": str(u.role) if u.role else "",
            "department": getattr(u.department, "name", "") or "",
            "has_system_access": bool(u.has_system_access or u.is_superuser),
            "state": state,
            "attendance_id": att.pk if att else None,
            "status": att.status if att else None,
            "check_in": att.check_in.strftime("%H:%M") if att and att.check_in else None,
            "check_out": att.check_out.strftime("%H:%M") if att and att.check_out else None,
            "is_late": bool(att and att.is_late),
            "worked_minutes": att.worked_minutes if att else None,
        })
    return {"date": str(day), "summary": summary, "rows": rows}
