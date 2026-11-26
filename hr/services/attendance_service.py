"""
hr/services/attendance_service.py
=================================

Write operations for Attendance.

Convention: services are the only place writes happen. Selectors read.
Views call services. Every service function:

- Takes an explicit ``actor`` (the user performing the action).
- Runs inside a transaction.
- Writes an audit row after state change.
- Raises hr.exceptions.* on rule violations, never returns None for
  an error case.
"""
from __future__ import annotations

from datetime import datetime, time

from django.db import transaction
from django.utils import timezone

from core.services.audit import record_audit_log
from hr.constants import AttendanceStatus
from hr.exceptions import AttendanceDuplicate, AttendanceNotFound
from hr.models import Attendance
from hr.models.attendance_model import LATE_THRESHOLD_HOUR, LATE_THRESHOLD_MINUTE


# --- Internal helper ---------------------------------------------------------

def _is_late(check_in_time):
    """True when a check-in time is after the configured threshold."""
    if check_in_time is None:
        return False
    return check_in_time > time(LATE_THRESHOLD_HOUR, LATE_THRESHOLD_MINUTE)


# --- Public operations -------------------------------------------------------

@transaction.atomic
def record_attendance(
    *,
    user,
    date,
    status=AttendanceStatus.PRESENT,
    check_in=None,
    check_out=None,
    notes="",
    actor,
):
    """File one attendance row for a user on a given date.

    Rules enforced here:
    - One live row per (user, date). If a row exists, raises
      AttendanceDuplicate rather than silently overwriting.
    - ``is_late`` is computed from check_in.
    - ``recorded_by`` is set to actor if actor != user, else left as user.

    Raises:
        AttendanceDuplicate: a live row already exists for that day.
    """
    if Attendance.objects.filter(user=user, date=date).exists():
        raise AttendanceDuplicate(
            message=f"Attendance already exists for {user} on {date}.",
        )

    att = Attendance.objects.create(
        user=user,
        date=date,
        status=status,
        check_in=check_in,
        check_out=check_out,
        is_late=_is_late(check_in),
        notes=notes,
        recorded_by=actor,
        created_by=actor,
        updated_by=actor,
    )

    record_audit_log(
        actor=actor,
        action="attendance.recorded",
        entity="hr.Attendance",
        entity_id=att.pk,
        extra={
            "user_id": str(user.pk),
            "date": str(date),
            "status": status,
            "is_late": att.is_late,
        },
    )
    return att


@transaction.atomic
def update_attendance(
    *,
    attendance_id,
    actor,
    status=None,
    check_in=None,
    check_out=None,
    notes=None,
):
    """Update an existing attendance row.

    Only supplied fields are changed. ``is_late`` is recomputed when
    check_in changes.

    Raises:
        AttendanceNotFound: no live row with that id.
    """
    att = Attendance.objects.filter(pk=attendance_id).first()
    if att is None:
        raise AttendanceNotFound()

    changed = []

    if status is not None and att.status != status:
        att.status = status
        changed.append("status")
    if check_in is not None and att.check_in != check_in:
        att.check_in = check_in
        att.is_late = _is_late(check_in)
        changed.extend(["check_in", "is_late"])
    if check_out is not None and att.check_out != check_out:
        att.check_out = check_out
        changed.append("check_out")
    if notes is not None and att.notes != notes:
        att.notes = notes
        changed.append("notes")

    if not changed:
        return att

    att.updated_by = actor
    changed.extend(["updated_by", "updated_at"])
    att.save(update_fields=list(set(changed)))

    record_audit_log(
        actor=actor,
        action="attendance.updated",
        entity="hr.Attendance",
        entity_id=att.pk,
        extra={"changed_fields": changed},
    )
    return att


@transaction.atomic
def file_leave_attendance(*, leave, actor):
    """Write ON_LEAVE attendance rows for every day in an approved leave.

    Called by hr.services.leave_service on approval. Idempotent: if a
    row already exists for a day, it is skipped.

    Returns the number of rows created.
    """
    from datetime import timedelta

    created = 0
    day = leave.start_date
    while day <= leave.end_date:
        _, was_created = Attendance.objects.get_or_create(
            user=leave.user,
            date=day,
            defaults={
                "status": AttendanceStatus.ON_LEAVE,
                "notes": f"Leave approved (leave id={leave.pk})",
                "recorded_by": actor,
                "created_by": actor,
                "updated_by": actor,
            },
        )
        if was_created:
            created += 1
        day += timedelta(days=1)

    if created:
        record_audit_log(
            actor=actor,
            action="attendance.leave_rows_created",
            entity="hr.Leave",
            entity_id=leave.pk,
            extra={"days_created": created},
        )
    return created


__all__ = [
    "file_leave_attendance",
    "record_attendance",
    "update_attendance",
]