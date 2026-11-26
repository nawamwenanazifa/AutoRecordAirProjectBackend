"""
hr/querysets/leave_qs.py
========================

Query helpers for Leave. Used by the approval service and by the
"my leaves" / "pending my approval" views.
"""
from datetime import date

from django.db.models import Q

from core.models import SoftDeleteQuerySet
from hr.constants import LeaveStatus, LeaveType


class LeaveQuerySet(SoftDeleteQuerySet):

    # --- By user ------------------------------------------------------------

    def for_user(self, user_id):
        return self.filter(user_id=user_id)

    # --- By status ----------------------------------------------------------

    def pending(self):
        return self.filter(status=LeaveStatus.PENDING)

    def approved(self):
        return self.filter(status=LeaveStatus.APPROVED)

    def rejected(self):
        return self.filter(status=LeaveStatus.REJECTED)

    def cancelled(self):
        return self.filter(status=LeaveStatus.CANCELLED)

    def decided(self):
        """Anything that has left the PENDING state."""
        return self.exclude(status=LeaveStatus.PENDING)

    # --- By type ------------------------------------------------------------

    def of_type(self, leave_type):
        return self.filter(leave_type=leave_type)

    # --- By date ------------------------------------------------------------

    def in_range(self, start, end):
        """Leaves that intersect [start, end].

        Standard interval-overlap check: leave.start <= end AND
        leave.end >= start.
        """
        return self.filter(start_date__lte=end, end_date__gte=start)

    def starting_after(self, day):
        return self.filter(start_date__gte=day)

    def current(self):
        """Leaves whose period includes today."""
        today = date.today()
        return self.filter(start_date__lte=today, end_date__gte=today)

    def upcoming(self):
        """Approved leaves that haven't started yet."""
        return self.approved().filter(start_date__gt=date.today())

    # --- Overlap check ------------------------------------------------------

    def overlapping(self, *, user_id, start, end, exclude_pk=None):
        """Live leaves for a user whose range intersects [start, end].

        Used by the service to refuse a request that overlaps an
        existing one. Optionally excludes a specific pk — useful when
        updating an existing leave.
        """
        qs = self.filter(
            user_id=user_id,
            start_date__lte=end,
            end_date__gte=start,
        )
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        return qs