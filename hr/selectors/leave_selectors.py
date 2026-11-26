"""
hr/selectors/leave_selectors.py
===============================

Read-side helpers for Leave.
"""
from hr.models import Leave


def list_leaves(*, filters=None):
    """Return a filtered, eager-loaded Leave queryset.

    Accepted filter keys:
        user            — user UUID
        status          — LeaveStatus value
        leave_type      — LeaveType value
        start           — inclusive lower bound on start_date
        end             — inclusive upper bound on end_date
        current         — truthy for leaves whose period includes today
    """
    qs = Leave.objects.select_related("user", "decided_by", "cancelled_by")

    if not filters:
        return qs

    if user := filters.get("user"):
        qs = qs.for_user(user)
    if status := filters.get("status"):
        qs = qs.filter(status=status)
    if leave_type := filters.get("leave_type"):
        qs = qs.of_type(leave_type)
    if start := filters.get("start"):
        qs = qs.filter(start_date__gte=start)
    if end := filters.get("end"):
        qs = qs.filter(end_date__lte=end)
    if filters.get("current") in ("true", "True", True):
        qs = qs.current()

    return qs


def get_leave(*, leave_id):
    """Return one Leave row with related objects preloaded, or None."""
    return (
        Leave.objects
        .select_related("user", "decided_by", "cancelled_by")
        .filter(pk=leave_id)
        .first()
    )


def pending_for_approver(*, approver_user):
    """Pending leaves awaiting a decision.

    Currently unfiltered by department — the view layer adds the
    department scope. The selector's job is to return the base set.
    """
    return (
        Leave.objects
        .pending()
        .select_related("user", "user__department")
        .order_by("start_date")
    )


def my_leaves(*, user_id):
    """All of a user's leaves, most recent first."""
    return Leave.objects.for_user(user_id)