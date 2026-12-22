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

import logging
from datetime import datetime, time, timedelta

from django.db import transaction
from django.utils import timezone

from core.services.audit import record_audit_log
from hr.constants import AttendanceStatus
from hr.exceptions import (
    AttendanceDuplicate,
    AttendanceNotFound,
    ClockInRefused,
    ClockOutRefused,
)
from hr.models import Attendance
from hr.models.attendance_model import LATE_THRESHOLD_HOUR, LATE_THRESHOLD_MINUTE


logger = logging.getLogger(__name__)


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
    if att.away_minutes and {"check_in", "check_out"} & set(changed) and att.check_in and att.check_out:
        # Corrected times that no longer contain the time away replace it.
        start = att.check_in.hour * 60 + att.check_in.minute
        end = att.check_out.hour * 60 + att.check_out.minute
        if (end - start) % (24 * 60) < att.away_minutes:
            att.away_minutes = 0
            changed.append("away_minutes")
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


# --- Clock-in / clock-out ----------------------------------------------------
# Signing in clocks a staff member in and signing out clocks them out
# (clock_in_on_login / clock_out_on_logout, called by the auth views).
# Signing back in on the same shift reopens it: the row keeps the first
# clock-in, and the time in between is counted as away, not worked.
#
# Times always come from the server clock in the station's time zone, so
# nobody can file an earlier arrival than the real one.

# A shift may run past midnight (night presenters): clock-out closes the
# open clock-in from today, or yesterday's while it is recent enough to be
# the same shift. An older one is a forgotten sign-out: it stays without a
# clock-out for HR to correct and never blocks a new day.
OVERNIGHT_SHIFT_MAX_HOURS = 14
_NOT_WORKING = {AttendanceStatus.ON_LEAVE, AttendanceStatus.HOLIDAY}


def _now_local():
    now = timezone.localtime()
    return now.date(), now.time().replace(microsecond=0)


def _minute_of_day(value):
    return value.hour * 60 + value.minute


def _could_be_same_shift(att):
    """Is a shift that started on ``att`` still plausibly running now?"""
    today, now = _now_local()
    if att.date == today:
        return True
    started = datetime.combine(att.date, att.check_in)
    return datetime.combine(today, now) - started < timedelta(hours=OVERNIGHT_SHIFT_MAX_HOURS)


def _recent_shifts(user):
    """Rows with a clock-in from today and yesterday, newest first."""
    today = timezone.localdate()
    return Attendance.objects.filter(
        user=user,
        date__range=(today - timedelta(days=1), today),
        check_in__isnull=False,
    ).order_by("-date")


def open_shift(user):
    """The attendance row with a clock-in and no clock-out, or None."""
    for att in _recent_shifts(user).filter(check_out__isnull=True):
        if _could_be_same_shift(att):
            return att
    return None


def _closed_shift_to_resume(user):
    """The shift a new clock-in continues: today's, or last night's when
    it was closed after midnight. None when this is a new shift."""
    today = timezone.localdate()
    for att in _recent_shifts(user).select_for_update().filter(check_out__isnull=False):
        if att.date == today:
            return att
        if att.check_out < att.check_in and _could_be_same_shift(att):
            return att
    return None


@transaction.atomic
def clock_in(*, user, notes="", actor=None, source="manual"):
    """Clock the user in now, or back in if they already clocked out of
    this shift. One row per day.

    ``actor`` is who did it: the user themselves, or HR clocking in an
    employee who has no system login. ``source`` ("manual" or "login")
    goes to the audit log.

    Raises ClockInRefused when the user is still clocked in, or is on
    approved leave or a holiday today.
    """
    actor = actor or user
    today, now = _now_local()

    still_open = open_shift(user)
    if still_open is not None:
        raise ClockInRefused(
            message=f"You are still clocked in since {still_open.check_in:%H:%M} on {still_open.date:%d %b}. Clock out first.",
        )

    att = Attendance.objects.select_for_update().filter(user=user, date=today).first()
    if att is not None:
        if att.status in _NOT_WORKING:
            raise ClockInRefused(
                message=f"Today is recorded as {att.get_status_display().lower()} for you. Ask HR to correct it if you are working.",
            )

    resumed = _closed_shift_to_resume(user)
    if resumed is not None:
        att = resumed
        att.away_minutes += max(0, _minute_of_day(now) - _minute_of_day(att.check_out))
        att.check_out = None
        if notes:
            att.notes = f"{att.notes}\n{notes}".strip()
        att.updated_by = actor
        att.save(update_fields=["away_minutes", "check_out", "notes", "updated_by", "updated_at"])
    elif att is not None:
        # HR marked the day (e.g. absent) before the user arrived.
        att.check_in = now
        att.is_late = _is_late(now)
        att.status = AttendanceStatus.LATE if att.is_late else AttendanceStatus.PRESENT
        if notes:
            att.notes = notes
        att.updated_by = actor
        att.save(update_fields=["check_in", "is_late", "status", "notes", "updated_by", "updated_at"])
    else:
        late = _is_late(now)
        att = Attendance.objects.create(
            user=user,
            date=today,
            status=AttendanceStatus.LATE if late else AttendanceStatus.PRESENT,
            check_in=now,
            is_late=late,
            notes=notes,
            recorded_by=actor,
            created_by=actor,
            updated_by=actor,
        )

    record_audit_log(
        actor=actor,
        action="attendance.clock_in",
        entity="hr.Attendance",
        entity_id=att.pk,
        extra={"user_id": str(user.pk), "date": str(att.date), "time": f"{now:%H:%M}", "is_late": att.is_late,
               "resumed": resumed is not None, "source": source},
    )
    return att


@transaction.atomic
def clock_out(*, user, notes="", actor=None, source="manual"):
    """Clock the user out now, closing their open shift. A cash handover
    already filed for the shift gets the clock-out and final duration.

    Raises ClockOutRefused when there is no open clock-in.
    """
    actor = actor or user
    att = open_shift(user)
    if att is None:
        raise ClockOutRefused(message="You are not clocked in.")
    _, now = _now_local()
    att.check_out = now
    if notes:
        att.notes = f"{att.notes}\n{notes}".strip() if att.notes else notes
    att.updated_by = actor
    att.save(update_fields=["check_out", "notes", "updated_by", "updated_at"])

    from finance.services.cash_handover_service import close_handover_shift

    close_handover_shift(attendance=att)

    record_audit_log(
        actor=actor,
        action="attendance.clock_out",
        entity="hr.Attendance",
        entity_id=att.pk,
        extra={"user_id": str(user.pk), "date": str(att.date), "time": f"{now:%H:%M}", "worked_minutes": att.worked_minutes,
               "source": source},
    )
    return att


def _clocks_with_login(user):
    """Staff only: advertisers signing in to their portal have no attendance."""
    return bool(user.is_active_staff) and getattr(user.role, "name", None) != "client"


def clock_in_on_login(user):
    """Clock a staff member in because they signed in.

    Returns the attendance row, or None when nothing changed (already
    clocked in, on leave, not staff). Never raises: a problem with
    attendance must not keep anyone out of the system.
    """
    if not _clocks_with_login(user):
        return None
    try:
        return clock_in(user=user, source="login")
    except ClockInRefused:
        return None
    except Exception:  # noqa: BLE001 - see docstring
        logger.exception("Could not clock in user %s on sign-in", user.pk)
        return None


def clock_out_on_logout(user):
    """Clock a staff member out because they signed out.

    Returns the attendance row, or None when they were not clocked in.
    Never raises: signing out always works.
    """
    if not _clocks_with_login(user):
        return None
    try:
        return clock_out(user=user, source="logout")
    except ClockOutRefused:
        return None
    except Exception:  # noqa: BLE001 - see docstring
        logger.exception("Could not clock out user %s on sign-out", user.pk)
        return None


__all__ = [
    "clock_in",
    "clock_in_on_login",
    "clock_out",
    "clock_out_on_logout",
    "file_leave_attendance",
    "open_shift",
    "record_attendance",
    "update_attendance",
]