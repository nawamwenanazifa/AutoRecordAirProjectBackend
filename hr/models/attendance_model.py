"""
hr/models/attendance_model.py
=============================

Daily attendance record for a staff member.

§2.D lists attendance as an optional feature. The model is nonetheless
built now because:
  - The Reports module (§2.F, §2.D) needs "Staff Activity Report"
    and "Department performance" — both derive from attendance.
  - Leave approval integrates with attendance: approved leave writes
    an ON_LEAVE attendance row automatically.

Design rules
------------
- One row per user per calendar date. Enforced by a unique constraint,
  not by application logic.
- The user FK cascades on delete — if a User is removed (which, per
  §6 audit requirements, should only happen for a genuinely defunct
  account), their attendance goes with them. In practice we soft-delete
  users instead.
- ``recorded_by`` captures who filed the row. Reception files for
  walk-ins; the employee themselves can file for their own check-in.
  This is who, not what — the audit trail captures the full sequence.
- ``is_late`` is a derived convenience flag: True when check_in is
  after ``LATE_THRESHOLD_HOUR``. Set by the service, not computed in
  a property, so reports can query it directly.
"""
from datetime import time

from django.conf import settings
from django.db import models

from core.models import BaseModel
from hr.constants import AttendanceStatus
from hr.managers.attendance_manager import (
    ActiveAttendanceManager,
    AllAttendanceManager,
)


# --- Module-level constants --------------------------------------------------
# The cutoff time after which a check-in counts as late. Change once here;
# the service and any report that filters on is_late pick it up.
LATE_THRESHOLD_HOUR = 9
LATE_THRESHOLD_MINUTE = 0


class Attendance(BaseModel):
    """
    One staff member's attendance on one calendar day.

    Invariant: (user, date) is unique among live rows. Re-filing for
    the same day must go through the service, which updates the
    existing row rather than creating a second one.
    """

    # --- Identity -----------------------------------------------------------
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="attendance_records",
        on_delete=models.CASCADE,
        help_text="The staff member whose attendance this row describes.",
    )
    date = models.DateField(
        db_index=True,
        help_text="Calendar date of the attendance record (station timezone).",
    )

    # --- Times --------------------------------------------------------------
    check_in = models.TimeField(
        null=True, blank=True,
        help_text="Local time the staff member checked in.",
    )
    check_out = models.TimeField(
        null=True, blank=True,
        help_text="Local time the staff member checked out.",
    )
    away_minutes = models.PositiveIntegerField(
        default=0,
        help_text=(
            "Minutes between a clock-out and the next clock-in on the same "
            "shift (signed out and back in). Not counted as worked."
        ),
    )

    # --- Classification -----------------------------------------------------
    status = models.CharField(
        max_length=20,
        choices=AttendanceStatus.choices,
        default=AttendanceStatus.PRESENT,
        db_index=True,
    )
    is_late = models.BooleanField(
        default=False,
        db_index=True,
        help_text=(
            "Derived flag: True when check_in > LATE_THRESHOLD_HOUR:"
            "LATE_THRESHOLD_MINUTE. Set by the service, not computed."
        ),
    )

    # --- Context ------------------------------------------------------------
    notes = models.TextField(
        blank=True, default="",
        help_text="Free-form notes, e.g. reason for lateness or early exit.",
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="attendance_recorded",
        null=True, blank=True,
        on_delete=models.SET_NULL,
        help_text=(
            "Who filed this row. May differ from `user` — e.g. Reception "
            "files attendance on behalf of a walk-in staff member."
        ),
    )

    # --- Managers -----------------------------------------------------------
    objects = ActiveAttendanceManager()
    all_objects = AllAttendanceManager()

    class Meta(BaseModel.Meta):
        ordering = ["-date", "user__first_name"]
        verbose_name = "Attendance record"
        verbose_name_plural = "Attendance records"
        indexes = [
            models.Index(fields=["user", "-date"]),
            models.Index(fields=["date", "status"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "date"],
                condition=models.Q(is_deleted=False),
                name="unique_attendance_per_user_per_day",
            ),
        ]

    def __str__(self):
        return f"{self.user} @ {self.date} ({self.get_status_display()})"

    @property
    def worked_minutes(self):
        """Minutes worked between check_in and check_out, without the time
        away in between (handles overnight)."""
        if self.check_out is None:
            return None
        return self.worked_minutes_until(self.check_out)

    def worked_minutes_until(self, end_time):
        """Minutes worked from check_in up to ``end_time``, or None."""
        if self.check_in is None or end_time is None:
            return None
        start = self.check_in.hour * 60 + self.check_in.minute
        span = end_time.hour * 60 + end_time.minute - start
        # The time away lies inside the shift, so a shorter span means the
        # shift ran past midnight.
        while span < self.away_minutes:
            span += 24 * 60
        return span - self.away_minutes


__all__ = ["Attendance", "LATE_THRESHOLD_HOUR", "LATE_THRESHOLD_MINUTE"]