"""
programs/tests/test_services.py
===============================

Tests for the Programs service layer — where §2.E is enforced.

The critical test is the payment gate refusal: "no program airs
without payment confirmation." This file proves the gate fires and
that the approval workflow transitions are guarded.

The conftest.py at the backend root seeds the roles for the session.
"""
import uuid
from datetime import date, datetime, timedelta, timezone as dt_timezone
from decimal import Decimal

import pytest

from accounts.models import Role, User
from clients.constants import ClientStatus, ClientType
from clients.models import Client
from core.constants.choices import ApprovalStatus, Frequency
from programs.constants import ClearanceStatus
from programs.exceptions import (
    AirtimeOverlap,
    AirtimeSlotAlreadyCleared,
    AirtimeSlotNotCleared,
    ClientNotActive,
    PaymentGateNotSatisfied,
    ProgramAlreadyInTargetStatus,
    ProgramNotApproved,
)
from programs.models import AirtimeSlot, Program, ProgramCategory
from programs.services import (
    approve_program,
    clear_airtime_slot,
    create_airtime_slot,
    log_airtime_completion,
    reject_program,
)


# =============================================================================
# TIME HELPERS
# -----------------------------------------------------------------------------
# All scheduled_start/end in the tests use timezone-aware datetimes, as the
# DB requires (USE_TZ=True).
# =============================================================================

def _slot_window(days_ahead=30):
    """Return (start, end) as aware datetimes one hour apart, N days out."""
    start = datetime.now(tz=dt_timezone.utc) + timedelta(days=days_ahead)
    start = start.replace(microsecond=0)
    end = start + timedelta(hours=1)
    return start, end


# =============================================================================
# FIXTURES
# =============================================================================

@pytest.fixture
def director_role(db):
    return Role.objects.get(name="director")


@pytest.fixture
def programs_director_role(db):
    return Role.objects.get(name="programs_director")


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
def programs_director_user(db, programs_director_role):
    u = User.objects.create_user(
        username="programsdirector1",
        email="pd1@example.com",
        password="TestPass123!",
    )
    u.role = programs_director_role
    u.save()
    return u


@pytest.fixture
def category(db):
    return ProgramCategory.objects.create(name="Advertisements")


@pytest.fixture
def pending_program(db, category, director_user):
    return Program.objects.create(
        name="Test Program (pending)",
        category=category,
        frequency=Frequency.DAILY,
        amount=Decimal("100000.00"),
        duration_minutes=30,
        approval_status=ApprovalStatus.PENDING,
        created_by=director_user,
        updated_by=director_user,
    )


@pytest.fixture
def approved_program(db, pending_program, director_user):
    return approve_program(
        program_id=pending_program.pk, actor=director_user,
    )


@pytest.fixture
def active_client(db, director_user):
    return Client.objects.create(
        client_type=ClientType.COMPANY,
        company_name="Test Client Co.",
        contact_person="Someone",
        email="client@example.com",
        phone_number="+256700000001",
        status=ClientStatus.ACTIVE,
        created_by=director_user,
        updated_by=director_user,
    )


@pytest.fixture
def suspended_client(db, director_user):
    return Client.objects.create(
        client_type=ClientType.COMPANY,
        company_name="Suspended Co.",
        contact_person="Someone Else",
        email="suspended@example.com",
        phone_number="+256700000002",
        status=ClientStatus.SUSPENDED,
        created_by=director_user,
        updated_by=director_user,
    )


# --- Payment-gate fixtures -------------------------------------------------
# The gate is a module-level callable. These fixtures install fakes for
# the duration of a test and restore the original afterwards.

@pytest.fixture
def granting_payment_gate():
    from programs.services import airtime_slot_service as svc
    original = svc._payment_confirmation_checker

    def always_true(*, client, scheduled_start, **kwargs):
        return True

    limit = svc._airing_limit_explainer
    svc.register_payment_confirmation_checker(always_true)
    svc.register_airing_limit_explainer(lambda **kwargs: "")
    yield
    svc._payment_confirmation_checker = original
    svc._airing_limit_explainer = limit


@pytest.fixture
def no_payment_gate():
    """Simulate Finance not having installed its checker (Finance's
    AppConfig.ready() installs it whenever the app is loaded)."""
    from programs.services import airtime_slot_service as svc
    original = svc._payment_confirmation_checker
    svc._payment_confirmation_checker = None
    yield
    svc._payment_confirmation_checker = original


@pytest.fixture
def denying_payment_gate():
    from programs.services import airtime_slot_service as svc
    original = svc._payment_confirmation_checker

    def always_false(*, client, scheduled_start, **kwargs):
        return False

    svc.register_payment_confirmation_checker(always_false)
    yield
    svc._payment_confirmation_checker = original


# =============================================================================
# PROGRAM APPROVAL
# =============================================================================

class TestApproveProgram:

    def test_approves_pending_program(self, pending_program, director_user):
        result = approve_program(
            program_id=pending_program.pk, actor=director_user,
        )
        assert result.approval_status == ApprovalStatus.APPROVED
        assert result.approved_by == director_user
        assert result.approved_at is not None

    def test_refuses_double_approval(self, approved_program, director_user):
        with pytest.raises(ProgramAlreadyInTargetStatus):
            approve_program(
                program_id=approved_program.pk, actor=director_user,
            )


class TestRejectProgram:

    def test_rejects_pending_program_with_reason(self, pending_program, director_user):
        result = reject_program(
            program_id=pending_program.pk,
            actor=director_user,
            reason="Not suitable for our audience",
        )
        assert result.approval_status == ApprovalStatus.REJECTED
        assert result.rejection_reason == "Not suitable for our audience"

    def test_refuses_empty_reason(self, pending_program, director_user):
        from core.exceptions import BusinessRuleViolation
        with pytest.raises(BusinessRuleViolation):
            reject_program(
                program_id=pending_program.pk,
                actor=director_user,
                reason="   ",
            )


# =============================================================================
# AIRTIME SCHEDULING — THE THREE GATES (§2.E)
# =============================================================================

class TestCreateAirtimeSlotGates:

    def test_refuses_when_program_not_approved(
        self, pending_program, active_client, director_user, granting_payment_gate,
    ):
        start, end = _slot_window()
        with pytest.raises(ProgramNotApproved):
            create_airtime_slot(
                program_id=pending_program.pk,
                client_id=active_client.pk,
                scheduled_start=start,
                scheduled_end=end,
                actor=director_user,
            )

    def test_refuses_when_client_not_active(
        self, approved_program, suspended_client, director_user, granting_payment_gate,
    ):
        start, end = _slot_window()
        with pytest.raises(ClientNotActive):
            create_airtime_slot(
                program_id=approved_program.pk,
                client_id=suspended_client.pk,
                scheduled_start=start,
                scheduled_end=end,
                actor=director_user,
            )

    def test_refuses_when_payment_gate_not_configured(
        self, approved_program, active_client, director_user, no_payment_gate,
    ):
        """No checker installed — §2.E refuses scheduling.

        This is the default state until Finance ships. It is the exact
        rule: you cannot air without payment confirmation, and until
        Finance exists, payment cannot be confirmed."""
        start, end = _slot_window()
        with pytest.raises(PaymentGateNotSatisfied) as exc:
            create_airtime_slot(
                program_id=approved_program.pk,
                client_id=active_client.pk,
                scheduled_start=start,
                scheduled_end=end,
                actor=director_user,
            )
        assert exc.value.code == "PAYMENT_GATE_NOT_CONFIGURED"

    def test_refuses_when_payment_not_confirmed(
        self, approved_program, active_client, director_user, denying_payment_gate,
    ):
        """Checker installed but says no — scheduling refused."""
        start, end = _slot_window()
        with pytest.raises(PaymentGateNotSatisfied):
            create_airtime_slot(
                program_id=approved_program.pk,
                client_id=active_client.pk,
                scheduled_start=start,
                scheduled_end=end,
                actor=director_user,
            )

    def test_creates_slot_when_all_gates_pass(
        self, approved_program, active_client, director_user, granting_payment_gate,
    ):
        start, end = _slot_window()
        slot = create_airtime_slot(
            program_id=approved_program.pk,
            client_id=active_client.pk,
            scheduled_start=start,
            scheduled_end=end,
            actor=director_user,
        )
        assert slot.clearance_status == ClearanceStatus.PENDING
        assert slot.program == approved_program
        assert slot.client == active_client


class TestAirtimeOverlap:

    def test_refuses_overlapping_slot_for_same_presenter(
        self, approved_program, active_client, programs_director_user, granting_payment_gate,
    ):
        start, end = _slot_window(days_ahead=10)

        create_airtime_slot(
            program_id=approved_program.pk,
            client_id=active_client.pk,
            scheduled_start=start,
            scheduled_end=end,
            presenter=programs_director_user,
            actor=programs_director_user,
        )

        # Second slot overlapping the first, same presenter.
        overlapping_start = start + timedelta(minutes=30)
        overlapping_end = end + timedelta(minutes=30)
        with pytest.raises(AirtimeOverlap):
            create_airtime_slot(
                program_id=approved_program.pk,
                client_id=active_client.pk,
                scheduled_start=overlapping_start,
                scheduled_end=overlapping_end,
                presenter=programs_director_user,
                actor=programs_director_user,
            )


# =============================================================================
# CLEARANCE AND COMPLETION
# =============================================================================

class TestClearAndComplete:

    def test_clear_pending_slot(
        self, approved_program, active_client, director_user, granting_payment_gate,
    ):
        start, end = _slot_window()
        slot = create_airtime_slot(
            program_id=approved_program.pk,
            client_id=active_client.pk,
            scheduled_start=start,
            scheduled_end=end,
            actor=director_user,
        )
        cleared = clear_airtime_slot(slot_id=slot.pk, actor=director_user)
        assert cleared.clearance_status == ClearanceStatus.CLEARED
        assert cleared.cleared_by == director_user
        assert cleared.cleared_at is not None

    def test_refuses_clearing_twice(
        self, approved_program, active_client, director_user, granting_payment_gate,
    ):
        start, end = _slot_window()
        slot = create_airtime_slot(
            program_id=approved_program.pk,
            client_id=active_client.pk,
            scheduled_start=start,
            scheduled_end=end,
            actor=director_user,
        )
        clear_airtime_slot(slot_id=slot.pk, actor=director_user)
        with pytest.raises(AirtimeSlotAlreadyCleared):
            clear_airtime_slot(slot_id=slot.pk, actor=director_user)

    def test_log_completion_on_cleared_slot(
        self, approved_program, active_client, director_user, granting_payment_gate,
    ):
        start, end = _slot_window()
        slot = create_airtime_slot(
            program_id=approved_program.pk,
            client_id=active_client.pk,
            scheduled_start=start,
            scheduled_end=end,
            actor=director_user,
        )
        clear_airtime_slot(slot_id=slot.pk, actor=director_user)
        completed = log_airtime_completion(
            slot_id=slot.pk, actor=director_user, notes="Aired fine",
        )
        assert completed.completion_logged_at is not None
        assert completed.completion_notes == "Aired fine"

    def test_refuses_completion_before_clearance(
        self, approved_program, active_client, director_user, granting_payment_gate,
    ):
        start, end = _slot_window()
        slot = create_airtime_slot(
            program_id=approved_program.pk,
            client_id=active_client.pk,
            scheduled_start=start,
            scheduled_end=end,
            actor=director_user,
        )
        with pytest.raises(AirtimeSlotNotCleared):
            log_airtime_completion(
                slot_id=slot.pk, actor=director_user, notes="Trying early",
            )