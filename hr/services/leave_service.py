"""
hr/services/leave_service.py
============================

Leave approval workflow.

This is the HR equivalent of the requisition workflow: a request moves
through explicit states, each transition has a rule, and no user may
approve their own request.

Lifecycle (enforced here, not in the model):

    create_leave_request  → PENDING
    approve_leave         → APPROVED  (from PENDING only, actor != requestor)
    reject_leave          → REJECTED  (from PENDING only, actor != requestor)
    cancel_leave          → CANCELLED (from PENDING, or from APPROVED
                                       if leave hasn't started yet)

Rules enforced:
- Only the requestor may cancel their own leave.
- Only a different user may approve/reject.
- Rejection requires a reason.
- Approval triggers file_leave_attendance (writes ON_LEAVE rows).
- Requests may not overlap existing approved leave for the same user.
- Every transition writes an audit row.
"""
from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from core.services.audit import record_audit_log
from hr.constants import LeaveStatus
from hr.exceptions import (
    CannotReviewSelf,
    LeaveAlreadyDecided,
    LeaveAlreadyInStatus,
    LeaveCannotBeCancelled,
    LeaveDatesInvalid,
    LeaveNotFound,
    LeaveOverlapsExisting,
)
from hr.models import Leave
from hr.services.attendance_service import file_leave_attendance


# --- Internal helpers --------------------------------------------------------

def _get_leave(leave_id):
    leave = Leave.objects.filter(pk=leave_id).first()
    if leave is None:
        raise LeaveNotFound()
    return leave


def _assert_no_overlap(*, user, start, end, exclude_pk=None):
    """Refuse a leave whose range intersects an approved live leave."""
    overlapping = Leave.objects.approved().overlapping(
        user_id=user.pk,
        start=start,
        end=end,
        exclude_pk=exclude_pk,
    )
    if overlapping.exists():
        raise LeaveOverlapsExisting()


# --- Public operations -------------------------------------------------------

@transaction.atomic
def create_leave_request(*, user, leave_type, start_date, end_date, reason, actor):
    """Create a leave request in PENDING state.

    Rules:
    - end_date >= start_date
    - range must not overlap an already-approved leave
    - reason is required

    Raises:
        LeaveDatesInvalid, LeaveOverlapsExisting.
    """
    if end_date < start_date:
        raise LeaveDatesInvalid()

    if not reason or not reason.strip():
        raise LeaveDatesInvalid(
            message="A reason is required.",
            code="HR_LEAVE_REASON_REQUIRED",
        )

    _assert_no_overlap(user=user, start=start_date, end=end_date)

    leave = Leave.objects.create(
        user=user,
        leave_type=leave_type,
        start_date=start_date,
        end_date=end_date,
        reason=reason.strip(),
        status=LeaveStatus.PENDING,
        created_by=actor,
        updated_by=actor,
    )

    record_audit_log(
        actor=actor,
        action="leave.requested",
        entity="hr.Leave",
        entity_id=leave.pk,
        extra={
            "user_id": str(user.pk),
            "leave_type": leave_type,
            "start": str(start_date),
            "end": str(end_date),
        },
    )
    return leave


@transaction.atomic
def approve_leave(*, leave_id, actor, decision_reason=""):
    """Approve a PENDING leave.

    Rules:
    - Only PENDING may be approved.
    - The approver must not be the requestor (§5.A, applied to HR).
    - Writes ON_LEAVE attendance rows for every day in the range.

    Raises:
        LeaveNotFound, LeaveAlreadyDecided, CannotReviewSelf.
    """
    leave = _get_leave(leave_id)

    if leave.status != LeaveStatus.PENDING:
        raise LeaveAlreadyDecided()

    if leave.user_id == actor.pk:
        raise CannotReviewSelf(
            message="You cannot approve your own leave request.",
        )

    leave.status = LeaveStatus.APPROVED
    leave.decided_by = actor
    leave.decided_at = timezone.now()
    leave.decision_reason = decision_reason or ""
    leave.updated_by = actor
    leave.save(update_fields=[
        "status", "decided_by", "decided_at",
        "decision_reason", "updated_by", "updated_at",
    ])

    file_leave_attendance(leave=leave, actor=actor)

    record_audit_log(
        actor=actor,
        action="leave.approved",
        entity="hr.Leave",
        entity_id=leave.pk,
        extra={"decision_reason": decision_reason},
    )
    return leave


@transaction.atomic
def reject_leave(*, leave_id, actor, reason):
    """Reject a PENDING leave.

    Rules:
    - Only PENDING may be rejected.
    - The approver must not be the requestor.
    - A reason is required.

    Raises:
        LeaveNotFound, LeaveAlreadyDecided, CannotReviewSelf.
    """
    leave = _get_leave(leave_id)

    if leave.status != LeaveStatus.PENDING:
        raise LeaveAlreadyDecided()

    if leave.user_id == actor.pk:
        raise CannotReviewSelf(
            message="You cannot reject your own leave request.",
        )

    if not reason or not reason.strip():
        raise LeaveDatesInvalid(
            message="A rejection reason is required.",
            code="HR_LEAVE_REJECTION_REASON_REQUIRED",
        )

    leave.status = LeaveStatus.REJECTED
    leave.decided_by = actor
    leave.decided_at = timezone.now()
    leave.decision_reason = reason.strip()
    leave.updated_by = actor
    leave.save(update_fields=[
        "status", "decided_by", "decided_at",
        "decision_reason", "updated_by", "updated_at",
    ])

    record_audit_log(
        actor=actor,
        action="leave.rejected",
        entity="hr.Leave",
        entity_id=leave.pk,
        extra={"reason": reason.strip()},
    )
    return leave


@transaction.atomic
def cancel_leave(*, leave_id, actor, reason=""):
    """Cancel a leave.

    Rules:
    - Only the requestor may cancel their own leave.
    - PENDING may always be cancelled.
    - APPROVED may only be cancelled if the leave hasn't started.

    Raises:
        LeaveNotFound, CannotReviewSelf (for non-requestor attempts),
        LeaveCannotBeCancelled.
    """
    leave = _get_leave(leave_id)

    if leave.user_id != actor.pk:
        raise CannotReviewSelf(
            message="You can only cancel your own leave request.",
        )

    if leave.status == LeaveStatus.CANCELLED:
        raise LeaveAlreadyInStatus()

    if leave.status == LeaveStatus.REJECTED:
        raise LeaveCannotBeCancelled(
            message="A rejected leave cannot be cancelled.",
        )

    if (
        leave.status == LeaveStatus.APPROVED
        and leave.start_date <= timezone.localdate()
    ):
        raise LeaveCannotBeCancelled(
            message="An approved leave that has already started cannot be cancelled.",
        )

    leave.status = LeaveStatus.CANCELLED
    leave.cancelled_by = actor
    leave.cancelled_at = timezone.now()
    leave.cancelled_reason = reason or ""
    leave.updated_by = actor
    leave.save(update_fields=[
        "status", "cancelled_by", "cancelled_at",
        "cancelled_reason", "updated_by", "updated_at",
    ])

    record_audit_log(
        actor=actor,
        action="leave.cancelled",
        entity="hr.Leave",
        entity_id=leave.pk,
        extra={"reason": reason},
    )
    return leave


@transaction.atomic
def record_leave(*, user, leave_type, start_date, end_date, reason, actor):
    """HR records a leave an employee has been given (e.g. one agreed on
    paper, or for an employee without a login). It is saved as APPROVED
    by the actor straight away and writes ON_LEAVE attendance.

    The no-self-approval rule still applies: HR cannot record their own
    leave this way; they request it like everyone else.
    """
    if user.pk == actor.pk:
        raise CannotReviewSelf(
            message="You cannot record your own leave. Request it so someone else approves it.",
        )
    leave = create_leave_request(
        user=user, leave_type=leave_type, start_date=start_date,
        end_date=end_date, reason=reason or "Recorded by HR", actor=actor,
    )
    return approve_leave(leave_id=leave.pk, actor=actor, decision_reason="Recorded by HR")


def leave_balances(*, year=None):
    """Annual leave taken and left this year for every active employee,
    against HRSettings.official_leave_days. Only APPROVED annual leave
    counts, and only the days that fall inside ``year``."""
    from datetime import date

    from django.contrib.auth import get_user_model

    from hr.constants import LeaveType
    from hr.services.payroll_service import get_hr_settings

    year = int(year or timezone.localdate().year)
    first, last = date(year, 1, 1), date(year, 12, 31)
    entitlement = get_hr_settings().official_leave_days

    taken = {}
    for leave in Leave.objects.approved().filter(
        leave_type=LeaveType.ANNUAL, start_date__lte=last, end_date__gte=first,
    ):
        start, end = max(leave.start_date, first), min(leave.end_date, last)
        taken[leave.user_id] = taken.get(leave.user_id, 0) + (end - start).days + 1

    User = get_user_model()
    rows = []
    for emp in User.objects.filter(is_active_staff=True).select_related("employee_type").order_by(
        "last_name", "first_name",
    ):
        used = taken.get(emp.pk, 0)
        rows.append({
            "employee": str(emp.pk),
            "full_name": emp.get_full_name() or emp.username,
            "employee_type_name": emp.employee_type.name if emp.employee_type_id else "",
            "entitled": entitlement,
            "taken": used,
            "remaining": entitlement - used,
        })
    return {"year": year, "official_leave_days": entitlement, "rows": rows}


__all__ = [
    "approve_leave",
    "cancel_leave",
    "create_leave_request",
    "leave_balances",
    "record_leave",
    "reject_leave",
]