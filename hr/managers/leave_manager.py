"""
hr/managers/leave_manager.py
============================

Active and All-Objects managers for Leave.
"""
from core.models import ActiveManager, AllObjectsManager
from hr.querysets.leave_qs import LeaveQuerySet


class ActiveLeaveManager(ActiveManager.from_queryset(LeaveQuerySet)):
    """Default manager — hides soft-deleted rows."""


class AllLeaveManager(AllObjectsManager.from_queryset(LeaveQuerySet)):
    """Unfiltered manager — includes soft-deleted rows. Admin/audit only."""