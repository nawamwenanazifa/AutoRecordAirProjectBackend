"""
hr/tests/test_services.py
=========================

Tests for the HR service layer — the business rules that must never
silently break.

Runs with pytest. Requires pytest-django to be installed:

    pip install pytest pytest-django

If you are running with Django's built-in test runner instead, run:

    python manage.py test hr.tests.test_services

The @pytest.mark.django_db decorator is a no-op under the Django test
runner, so this file works with both.
"""
import uuid
from datetime import date, timedelta

import pytest

from accounts.models import Role, User
from hr.constants import AttendanceStatus, LeaveStatus, LeaveType, PerformanceRating
from hr.exceptions import (
    CannotReviewSelf,
    LeaveAlreadyDecided,
    LeaveCannotBeCancelled,
    LeaveDatesInvalid,
    LeaveNotFound,
    LeaveOverlapsExisting,
)
from hr.models import Attendance, Leave, PerformanceReview
from hr.services import (
    approve_leave,
    cancel_leave,
    create_leave_request,
    create_review,
    record_attendance,
    reject_leave,
)


# =============================================================================
# FIXTURES
# =============================================================================

@pytest.fixture
def director_role(db):
    return Role.objects.get(name="director")


@pytest.fixture
def hr_role(db):
    return Role.objects.get(name="hr_officer")


@pytest.fixture
def staff_user(db):
    """A regular staff member with no HR authority."""
    return User.objects.create_user(
        username="staff1",
        email="staff1@example.com",
        password="TestPass123!",
    )


@pytest.fixture
def director_user(db, director_role):
    u = User.objects.create_user(
        username="director1",
        email="director1@example.com",
        password="TestPass123!",
    )
    u.role = director_role
    u.save()
    return u


@pytest.fixture
def hr_user(db, hr_role):
    u = User.objects.create_user(
        username="hr1",
        email="hr1@example.com",
        password="TestPass123!",
    )
    u.role = hr_role
    u.save()
    return u


# =============================================================================
# LEAVE: CREATE
# =============================================================================

class TestCreateLeaveRequest:
    def test_creates_leave_in_pending_state(self, staff_user):
        leave = create_leave_request(
            user=staff_user,
            leave_type=LeaveType.ANNUAL,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 5),
            reason="Family event",
            actor=staff_user,
        )
        assert leave.status == LeaveStatus.PENDING
        assert leave.duration_days == 5
        assert leave.created_by == staff_user

    def test_rejects_end_before_start(self, staff_user):
        with pytest.raises(LeaveDatesInvalid):
            create_leave_request(
                user=staff_user,
                leave_type=LeaveType.ANNUAL,
                start_date=date(2026, 12, 5),
                end_date=date(2026, 12, 1),
                reason="Bad dates",
                actor=staff_user,
            )

    def test_rejects_empty_reason(self, staff_user):
        with pytest.raises(LeaveDatesInvalid):
            create_leave_request(
                user=staff_user,
                leave_type=LeaveType.ANNUAL,
                start_date=date(2026, 12, 1),
                end_date=date(2026, 12, 5),
                reason="   ",
                actor=staff_user,
            )

    def test_rejects_overlap_with_approved_leave(self, staff_user, director_user):
        # Approve an existing leave.
        first = create_leave_request(
            user=staff_user,
            leave_type=LeaveType.ANNUAL,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 5),
            reason="First",
            actor=staff_user,
        )
        approve_leave(leave_id=first.pk, actor=director_user)

        # Overlapping second request should be refused.
        with pytest.raises(LeaveOverlapsExisting):
            create_leave_request(
                user=staff_user,
                leave_type=LeaveType.SICK,
                start_date=date(2026, 12, 4),
                end_date=date(2026, 12, 8),
                reason="Overlaps",
                actor=staff_user,
            )

    def test_allows_non_overlapping_leave(self, staff_user, director_user):
        first = create_leave_request(
            user=staff_user,
            leave_type=LeaveType.ANNUAL,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 5),
            reason="First",
            actor=staff_user,
        )
        approve_leave(leave_id=first.pk, actor=director_user)

        # Non-overlapping second request is fine.
        second = create_leave_request(
            user=staff_user,
            leave_type=LeaveType.SICK,
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 12),
            reason="Second",
            actor=staff_user,
        )
        assert second.status == LeaveStatus.PENDING


# =============================================================================
# LEAVE: APPROVE
# =============================================================================

class TestApproveLeave:
    def test_approves_pending_leave(self, staff_user, director_user):
        leave = create_leave_request(
            user=staff_user,
            leave_type=LeaveType.ANNUAL,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 3),
            reason="Approved case",
            actor=staff_user,
        )
        result = approve_leave(leave_id=leave.pk, actor=director_user)

        assert result.status == LeaveStatus.APPROVED
        assert result.decided_by == director_user
        assert result.decided_at is not None

    def test_refuses_self_approval(self, staff_user):
        """The critical rule from §5.A."""
        leave = create_leave_request(
            user=staff_user,
            leave_type=LeaveType.ANNUAL,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 3),
            reason="Self approval attempt",
            actor=staff_user,
        )
        with pytest.raises(CannotReviewSelf):
            approve_leave(leave_id=leave.pk, actor=staff_user)

    def test_refuses_approving_already_decided(self, staff_user, director_user):
        leave = create_leave_request(
            user=staff_user,
            leave_type=LeaveType.ANNUAL,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 3),
            reason="Double approval",
            actor=staff_user,
        )
        approve_leave(leave_id=leave.pk, actor=director_user)

        with pytest.raises(LeaveAlreadyDecided):
            approve_leave(leave_id=leave.pk, actor=director_user)

    def test_approval_creates_on_leave_attendance_rows(self, staff_user, director_user):
        leave = create_leave_request(
            user=staff_user,
            leave_type=LeaveType.ANNUAL,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 3),  # 3 days
            reason="Approved, checks attendance",
            actor=staff_user,
        )
        approve_leave(leave_id=leave.pk, actor=director_user)

        rows = Attendance.objects.filter(
            user=staff_user,
            date__gte=date(2026, 12, 1),
            date__lte=date(2026, 12, 3),
        )
        assert rows.count() == 3
        assert all(r.status == AttendanceStatus.ON_LEAVE for r in rows)

    def test_approve_missing_leave_raises_not_found(self, director_user):
        with pytest.raises(LeaveNotFound):
            approve_leave(leave_id=uuid.uuid4(), actor=director_user)


# =============================================================================
# LEAVE: REJECT
# =============================================================================

class TestRejectLeave:
    def test_rejects_pending_leave(self, staff_user, director_user):
        leave = create_leave_request(
            user=staff_user,
            leave_type=LeaveType.ANNUAL,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 3),
            reason="To be rejected",
            actor=staff_user,
        )
        result = reject_leave(
            leave_id=leave.pk,
            actor=director_user,
            reason="Insufficient coverage",
        )
        assert result.status == LeaveStatus.REJECTED
        assert result.decision_reason == "Insufficient coverage"

    def test_rejects_self_rejection(self, staff_user):
        leave = create_leave_request(
            user=staff_user,
            leave_type=LeaveType.ANNUAL,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 3),
            reason="Self reject attempt",
            actor=staff_user,
        )
        with pytest.raises(CannotReviewSelf):
            reject_leave(
                leave_id=leave.pk,
                actor=staff_user,
                reason="Trying to bypass",
            )

    def test_rejects_empty_reason(self, staff_user, director_user):
        leave = create_leave_request(
            user=staff_user,
            leave_type=LeaveType.ANNUAL,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 3),
            reason="No reason given",
            actor=staff_user,
        )
        with pytest.raises(LeaveDatesInvalid):
            reject_leave(leave_id=leave.pk, actor=director_user, reason="")


# =============================================================================
# LEAVE: CANCEL
# =============================================================================

class TestCancelLeave:
    def test_requestor_can_cancel_pending(self, staff_user):
        leave = create_leave_request(
            user=staff_user,
            leave_type=LeaveType.ANNUAL,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 3),
            reason="Will cancel",
            actor=staff_user,
        )
        result = cancel_leave(
            leave_id=leave.pk, actor=staff_user, reason="Changed plans",
        )
        assert result.status == LeaveStatus.CANCELLED
        assert result.cancelled_by == staff_user

    def test_non_requestor_cannot_cancel(self, staff_user, director_user):
        leave = create_leave_request(
            user=staff_user,
            leave_type=LeaveType.ANNUAL,
            start_date=date(2026, 12, 1),
            end_date=date(2026, 12, 3),
            reason="Not yours to cancel",
            actor=staff_user,
        )
        with pytest.raises(CannotReviewSelf):
            cancel_leave(leave_id=leave.pk, actor=director_user, reason="Trying")

    def test_cannot_cancel_started_approved_leave(self, staff_user, director_user):
        # Leave starting in the past.
        start = date.today() - timedelta(days=1)
        end = date.today() + timedelta(days=1)
        leave = create_leave_request(
            user=staff_user,
            leave_type=LeaveType.ANNUAL,
            start_date=start,
            end_date=end,
            reason="Already started",
            actor=staff_user,
        )
        approve_leave(leave_id=leave.pk, actor=director_user)

        with pytest.raises(LeaveCannotBeCancelled):
            cancel_leave(leave_id=leave.pk, actor=staff_user, reason="Late cancel")


# =============================================================================
# ATTENDANCE
# =============================================================================

class TestRecordAttendance:
    def test_records_present_row(self, staff_user, hr_user):
        att = record_attendance(
            user=staff_user,
            date=date(2026, 11, 15),
            status=AttendanceStatus.PRESENT,
            actor=hr_user,
        )
        assert att.status == AttendanceStatus.PRESENT
        assert att.recorded_by == hr_user

    def test_refuses_duplicate_day(self, staff_user, hr_user):
        record_attendance(
            user=staff_user,
            date=date(2026, 11, 15),
            status=AttendanceStatus.PRESENT,
            actor=hr_user,
        )
        from hr.exceptions import AttendanceDuplicate
        with pytest.raises(AttendanceDuplicate):
            record_attendance(
                user=staff_user,
                date=date(2026, 11, 15),
                status=AttendanceStatus.PRESENT,
                actor=hr_user,
            )


# =============================================================================
# PERFORMANCE
# =============================================================================

class TestCreatePerformanceReview:
    def test_creates_review(self, staff_user, director_user):
        review = create_review(
            user=staff_user,
            reviewed_by=director_user,
            period_start=date(2026, 1, 1),
            period_end=date(2026, 6, 30),
            rating=PerformanceRating.EXCEEDS_EXPECTATIONS,
            notes="Great work this half",
            actor=director_user,
        )
        assert review.rating == PerformanceRating.EXCEEDS_EXPECTATIONS
        assert review.period_days == 181

    def test_refuses_self_review(self, director_user):
        with pytest.raises(CannotReviewSelf):
            create_review(
                user=director_user,
                reviewed_by=director_user,
                period_start=date(2026, 1, 1),
                period_end=date(2026, 6, 30),
                rating=PerformanceRating.OUTSTANDING,
                notes="Self-review attempt",
                actor=director_user,
            )