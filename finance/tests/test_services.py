"""
finance/tests/test_services.py
==============================

Tests for the Finance service layer. The critical test is
``test_is_payment_confirmed_*`` — that function IS the §2.E gate for
airtime scheduling. If it returns wrong, unpaid programs air.

The conftest.py at the backend root seeds roles for the session.
"""
import uuid
from datetime import date, datetime, timedelta, timezone as dt_timezone
from decimal import Decimal

import pytest

from accounts.models import Role, User
from clients.constants import ClientStatus, ClientType
from clients.models import Client
from core.constants.choices import PaymentMethod
from finance.constants import (
    BudgetStatus,
    ExpenseCategory,
    InvoiceStatus,
    RevenueCategory,
)
from finance.exceptions import (
    BudgetAlreadyClosed,
    CannotConfirmOwnPayment,
    InvalidBudgetPeriod,
    InvoiceAlreadyPaid,
    InvoiceCancelled,
    PaymentAlreadyConfirmed,
    PaymentExceedsInvoice,
)
from finance.models import Budget, Expense, Invoice, Payment
from finance.services import (
    approve_budget,
    cancel_invoice,
    close_budget,
    confirm_payment,
    create_budget,
    is_payment_confirmed,
    issue_invoice,
    record_expense,
    record_payment,
)


# =============================================================================
# FIXTURES
# =============================================================================

@pytest.fixture
def director_role(db):
    return Role.objects.get(name="director")


@pytest.fixture
def finance_role(db):
    return Role.objects.get(name="finance")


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
def finance_user(db, finance_role):
    u = User.objects.create_user(
        username="finance1",
        email="finance1@example.com",
        password="TestPass123!",
    )
    u.role = finance_role
    u.save()
    return u


@pytest.fixture
def client(db, director_user):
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
def invoice(db, client, finance_user):
    """An ISSUED invoice for the whole of December 2026."""
    return issue_invoice(
        client_id=client.pk,
        category=RevenueCategory.ADVERTISEMENT,
        amount=Decimal("1000000.00"),
        currency="UGX",
        period_start=date(2026, 12, 1),
        period_end=date(2026, 12, 31),
        due_at=date(2026, 12, 25),
        description="December advertising package",
        actor=finance_user,
    )


# =============================================================================
# INVOICE
# =============================================================================

class TestIssueInvoice:

    def test_issues_invoice_with_generated_reference(self, client, finance_user):
        inv = issue_invoice(
            client_id=client.pk,
            category=RevenueCategory.SPONSORSHIP,
            amount=Decimal("500000.00"),
            currency="UGX",
            period_start=date(2027, 1, 1),
            period_end=date(2027, 1, 31),
            actor=finance_user,
        )
        assert inv.status == InvoiceStatus.ISSUED
        assert inv.reference_number.startswith("INV-")
        assert inv.issued_by == finance_user


class TestCancelInvoice:

    def test_cancels_unpaid_invoice(self, invoice, finance_user):
        result = cancel_invoice(
            invoice_id=invoice.pk, actor=finance_user, reason="Wrong amount",
        )
        assert result.status == InvoiceStatus.CANCELLED
        assert result.cancelled_by == finance_user


# =============================================================================
# PAYMENT RECORDING
# =============================================================================

class TestRecordPayment:

    def test_records_unconfirmed_payment(self, invoice, finance_user):
        p = record_payment(
            invoice_id=invoice.pk,
            amount=Decimal("400000.00"),
            method=PaymentMethod.BANK_TRANSFER,
            received_at=datetime.now(tz=dt_timezone.utc),
            actor=finance_user,
            reference_number="BANK-ABC-123",
        )
        assert p.confirmed_at is None
        assert p.recorded_by == finance_user

    def test_refuses_payment_exceeding_balance(self, invoice, finance_user):
        with pytest.raises(PaymentExceedsInvoice):
            record_payment(
                invoice_id=invoice.pk,
                amount=Decimal("1500000.00"),
                method=PaymentMethod.CASH,
                received_at=datetime.now(tz=dt_timezone.utc),
                actor=finance_user,
            )

    def test_refuses_payment_on_cancelled_invoice(self, invoice, finance_user):
        cancel_invoice(
            invoice_id=invoice.pk, actor=finance_user, reason="Testing",
        )
        with pytest.raises(InvoiceCancelled):
            record_payment(
                invoice_id=invoice.pk,
                amount=Decimal("100000.00"),
                method=PaymentMethod.CASH,
                received_at=datetime.now(tz=dt_timezone.utc),
                actor=finance_user,
            )


# =============================================================================
# PAYMENT CONFIRMATION
# =============================================================================

class TestConfirmPayment:

    def test_confirmation_generates_receipt(self, invoice, finance_user, director_user):
        p = record_payment(
            invoice_id=invoice.pk,
            amount=Decimal("400000.00"),
            method=PaymentMethod.BANK_TRANSFER,
            received_at=datetime.now(tz=dt_timezone.utc),
            actor=finance_user,
        )
        confirmed = confirm_payment(payment_id=p.pk, actor=director_user)
        assert confirmed.confirmed_at is not None
        assert confirmed.receipt_number.startswith("RCP-")
        assert confirmed.confirmed_by == director_user

    def test_refuses_self_confirmation(self, invoice, finance_user):
        """Segregation of duties — the recorder cannot confirm."""
        p = record_payment(
            invoice_id=invoice.pk,
            amount=Decimal("400000.00"),
            method=PaymentMethod.CASH,
            received_at=datetime.now(tz=dt_timezone.utc),
            actor=finance_user,
        )
        with pytest.raises(CannotConfirmOwnPayment):
            confirm_payment(payment_id=p.pk, actor=finance_user)

    def test_partial_confirmation_sets_invoice_status(self, invoice, finance_user, director_user):
        p = record_payment(
            invoice_id=invoice.pk,
            amount=Decimal("400000.00"),
            method=PaymentMethod.MOBILE_MONEY,
            received_at=datetime.now(tz=dt_timezone.utc),
            actor=finance_user,
        )
        confirm_payment(payment_id=p.pk, actor=director_user)
        invoice.refresh_from_db()
        assert invoice.status == InvoiceStatus.PARTIAL

    def test_full_payment_sets_invoice_paid(self, invoice, finance_user, director_user):
        p = record_payment(
            invoice_id=invoice.pk,
            amount=Decimal("1000000.00"),
            method=PaymentMethod.CHEQUE,
            received_at=datetime.now(tz=dt_timezone.utc),
            actor=finance_user,
        )
        confirm_payment(payment_id=p.pk, actor=director_user)
        invoice.refresh_from_db()
        assert invoice.status == InvoiceStatus.PAID

    def test_cannot_confirm_twice(self, invoice, finance_user, director_user):
        p = record_payment(
            invoice_id=invoice.pk,
            amount=Decimal("100000.00"),
            method=PaymentMethod.CASH,
            received_at=datetime.now(tz=dt_timezone.utc),
            actor=finance_user,
        )
        confirm_payment(payment_id=p.pk, actor=director_user)
        with pytest.raises(PaymentAlreadyConfirmed):
            confirm_payment(payment_id=p.pk, actor=director_user)


# =============================================================================
# THE PAYMENT GATE — is_payment_confirmed
# -----------------------------------------------------------------------------
# These tests are the executable form of §2.E's payment gate. If any of
# them fail, unpaid programs can air. They are the most important tests
# in this file.
# =============================================================================

class TestPaymentGate:
    """`is_payment_confirmed` answers "has this client paid for airtime
    covering this period?" — the question Programs asks before scheduling."""

    def test_returns_false_when_no_payment_exists(self, client):
        result = is_payment_confirmed(
            client=client,
            scheduled_start=datetime(2026, 12, 15, 10, 0, tzinfo=dt_timezone.utc),
        )
        assert result is False

    def test_returns_false_when_payment_unconfirmed(self, invoice, finance_user):
        record_payment(
            invoice_id=invoice.pk,
            amount=Decimal("1000000.00"),
            method=PaymentMethod.CASH,
            received_at=datetime.now(tz=dt_timezone.utc),
            actor=finance_user,
        )
        result = is_payment_confirmed(
            client=invoice.client,
            scheduled_start=datetime(2026, 12, 15, 10, 0, tzinfo=dt_timezone.utc),
        )
        assert result is False

    def test_returns_true_when_payment_confirmed_for_period(
        self, invoice, finance_user, director_user,
    ):
        p = record_payment(
            invoice_id=invoice.pk,
            amount=Decimal("1000000.00"),
            method=PaymentMethod.BANK_TRANSFER,
            received_at=datetime.now(tz=dt_timezone.utc),
            actor=finance_user,
        )
        confirm_payment(payment_id=p.pk, actor=director_user)

        result = is_payment_confirmed(
            client=invoice.client,
            scheduled_start=datetime(2026, 12, 15, 10, 0, tzinfo=dt_timezone.utc),
        )
        assert result is True

    def test_returns_false_when_scheduled_date_outside_invoice_period(
        self, invoice, finance_user, director_user,
    ):
        """Invoice covers December 2026 — a January airing is not covered."""
        p = record_payment(
            invoice_id=invoice.pk,
            amount=Decimal("1000000.00"),
            method=PaymentMethod.CASH,
            received_at=datetime.now(tz=dt_timezone.utc),
            actor=finance_user,
        )
        confirm_payment(payment_id=p.pk, actor=director_user)

        result = is_payment_confirmed(
            client=invoice.client,
            scheduled_start=datetime(2027, 1, 15, 10, 0, tzinfo=dt_timezone.utc),
        )
        assert result is False

    def test_returns_false_for_different_client(self, invoice, finance_user, director_user, director_role):
        """Another client's payment doesn't unlock this client."""
        other = Client.objects.create(
            client_type=ClientType.COMPANY,
            company_name="Other Co.",
            contact_person="Other",
            email="other@example.com",
            phone_number="+256700000099",
            status=ClientStatus.ACTIVE,
            created_by=director_user,
            updated_by=director_user,
        )
        p = record_payment(
            invoice_id=invoice.pk,
            amount=Decimal("1000000.00"),
            method=PaymentMethod.CASH,
            received_at=datetime.now(tz=dt_timezone.utc),
            actor=finance_user,
        )
        confirm_payment(payment_id=p.pk, actor=director_user)

        result = is_payment_confirmed(
            client=other,
            scheduled_start=datetime(2026, 12, 15, 10, 0, tzinfo=dt_timezone.utc),
        )
        assert result is False


# =============================================================================
# EXPENSE
# =============================================================================

class TestRecordExpense:

    def test_records_expense_with_generated_reference(self, finance_user):
        e = record_expense(
            category=ExpenseCategory.UTILITIES,
            description="December electricity bill",
            paid_to="Umeme Ltd",
            amount=Decimal("250000.00"),
            currency="UGX",
            incurred_on=date(2026, 12, 5),
            actor=finance_user,
        )
        assert e.reference_number.startswith("EXP-")
        assert e.amount == Decimal("250000.00")


# =============================================================================
# BUDGET
# =============================================================================

class TestBudget:

    def test_create_budget(self, finance_user):
        b = create_budget(
            name="Q1 2027 Marketing",
            amount=Decimal("5000000.00"),
            currency="UGX",
            period_start=date(2027, 1, 1),
            period_end=date(2027, 3, 31),
            actor=finance_user,
        )
        assert b.status == BudgetStatus.DRAFT

    def test_rejects_inverted_period(self, finance_user):
        with pytest.raises(InvalidBudgetPeriod):
            create_budget(
                name="Bad period",
                amount=Decimal("100000.00"),
                currency="UGX",
                period_start=date(2027, 3, 31),
                period_end=date(2027, 1, 1),
                actor=finance_user,
            )

    def test_approve_then_close(self, finance_user, director_user):
        b = create_budget(
            name="Q1 2027 Marketing",
            amount=Decimal("5000000.00"),
            currency="UGX",
            period_start=date(2027, 1, 1),
            period_end=date(2027, 3, 31),
            actor=finance_user,
        )
        approve_budget(budget_id=b.pk, actor=director_user)
        b.refresh_from_db()
        assert b.status == BudgetStatus.APPROVED

        close_budget(budget_id=b.pk, actor=director_user)
        b.refresh_from_db()
        assert b.status == BudgetStatus.CLOSED

    def test_close_is_idempotent_safe(self, finance_user, director_user):
        b = create_budget(
            name="Test",
            amount=Decimal("100000.00"),
            currency="UGX",
            period_start=date(2027, 1, 1),
            period_end=date(2027, 1, 31),
            actor=finance_user,
        )
        close_budget(budget_id=b.pk, actor=director_user)
        with pytest.raises(BudgetAlreadyClosed):
            close_budget(budget_id=b.pk, actor=director_user)