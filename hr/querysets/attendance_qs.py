"""
hr/querysets/attendance_qs.py
=============================

Query helpers for Attendance. Chainable, no side effects.
"""
from datetime import date, timedelta

from django.db.models import Q

from core.models import SoftDeleteQuerySet
from hr.constants import AttendanceStatus


class AttendanceQuerySet(SoftDeleteQuerySet):

    # --- By user ------------------------------------------------------------

    def for_user(self, user_id):
        return self.filter(user_id=user_id)

    # --- By date range ------------------------------------------------------

    def on_date(self, day):
        return self.filter(date=day)

    def in_range(self, start, end):
        """Inclusive range: start <= date <= end."""
        return self.filter(date__gte=start, date__lte=end)

    def last_n_days(self, n):
        today = date.today()
        return self.in_range(today - timedelta(days=n - 1), today)

    # --- By status ----------------------------------------------------------

    def present(self):
        return self.filter(status=AttendanceStatus.PRESENT)

    def absent(self):
        return self.filter(status=AttendanceStatus.ABSENT)

    def late(self):
        return self.filter(is_late=True)

    def on_leave(self):
        return self.filter(status=AttendanceStatus.ON_LEAVE)

    # --- Aggregations -------------------------------------------------------

    def for_user_in_range(self, user_id, start, end):
        return self.for_user(user_id).in_range(start, end)

    def late_count(self):
        return self.late().count()