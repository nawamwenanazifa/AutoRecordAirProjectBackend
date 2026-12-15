"""
Requisition & Payment Authorization chain (Requisition spec §2–§9),
driven through the API as each department would.
"""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from tests.helpers import make_user


def _api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def staff(db):
    return {r: make_user(r) for r in ["reporter", "finance", "station_manager", "director", "accountant"]}


def _create(staff, amount="250000.00", department=None):
    body = {
        "category": "equipment", "description": "New studio microphone",
        "justification": "Old one failed", "amount": amount,
    }
    if department is not None:
        body["department"] = str(department.pk)
    r = _api(staff["reporter"]).post("/api/v1/requisitions/create/", body, format="json")
    assert r.status_code == 201, r.data
    return r.data["id"]


def _step(user, rid, action, **body):
    return _api(user).post(f"/api/v1/requisitions/{rid}/{action}/", body, format="json")


@pytest.mark.django_db
def test_full_chain_records_expense_notifies_and_audits(staff):
    from core.models import AuditLog
    from finance.models import Expense
    from notifications.models import Notification

    rid = _create(staff)
    assert _step(staff["reporter"], rid, "submit").status_code == 200
    assert Notification.objects.filter(recipient=staff["finance"], entity_id=str(rid)).count() == 1

    assert _step(staff["finance"], rid, "finance_receive").status_code == 200
    assert _step(staff["finance"], rid, "finance_forward_to_sm", comment="Within budget").status_code == 200
    assert _step(staff["station_manager"], rid, "sm_approve").status_code == 200
    assert _step(staff["finance"], rid, "finance_send_to_director").status_code == 200
    assert _step(staff["director"], rid, "director_authorize").status_code == 200
    assert Notification.objects.filter(recipient=staff["accountant"], entity_id=str(rid)).exists()

    # Payment reference is mandatory.
    assert _step(staff["accountant"], rid, "execute_payment").status_code == 422
    r = _step(staff["accountant"], rid, "execute_payment", payment_reference="CHQ-0042")
    assert r.status_code == 200, r.data
    assert r.data["status"] == "payment_processed"

    expense = Expense.objects.get(requisition_id=rid)
    assert expense.amount == Decimal("250000.00")
    assert Notification.objects.filter(recipient=staff["reporter"], entity_id=str(rid)).exists()
    assert _step(staff["finance"], rid, "close").status_code == 200

    actions = set(AuditLog.objects.filter(entity_id=str(rid)).values_list("action", flat=True))
    assert {"requisition.submitted", "requisition.sm_approved", "requisition.authorized",
            "requisition.payment_executed", "requisition.closed"} <= actions


@pytest.mark.django_db
def test_cannot_skip_a_level(staff):
    rid = _create(staff)
    _step(staff["reporter"], rid, "submit")
    # Director tries to authorize before Finance and the Station Manager.
    r = _step(staff["director"], rid, "director_authorize")
    assert r.status_code == 422 and "sent_to_director" in str(r.data)


@pytest.mark.django_db
def test_decline_returns_to_finance_who_can_resend_or_close(staff):
    rid = _create(staff)
    _step(staff["reporter"], rid, "submit")
    _step(staff["finance"], rid, "finance_receive")
    _step(staff["finance"], rid, "finance_forward_to_sm")
    r = _step(staff["station_manager"], rid, "sm_decline", reason="Get a second quote")
    assert r.status_code == 200 and r.data["status"] == "declined_by_station_manager"
    assert r.data["is_open"] is True

    r = _step(staff["finance"], rid, "finance_forward_to_sm", comment="Second quote attached")
    assert r.status_code == 200 and r.data["status"] == "sent_to_station_manager"
    _step(staff["station_manager"], rid, "sm_decline", reason="Still too high")
    r = _step(staff["finance"], rid, "close", comment="Dropped")
    assert r.status_code == 200 and r.data["status"] == "closed"


@pytest.mark.django_db
def test_budget_is_checked_before_approval(staff):
    from accounts.models import Department
    from finance.constants import BudgetStatus
    from finance.models import Budget

    dept = Department.objects.create(name="Technical", code="TEC")
    today = timezone.localdate()
    Budget.objects.create(
        name="Q4 Technical", department=dept, amount=Decimal("100000.00"),
        period_start=today - timedelta(days=10), period_end=today + timedelta(days=80),
        status=BudgetStatus.APPROVED,
    )
    rid = _create(staff, amount="250000.00", department=dept)
    _step(staff["reporter"], rid, "submit")
    _step(staff["finance"], rid, "finance_receive")
    _step(staff["finance"], rid, "finance_forward_to_sm")
    r = _step(staff["station_manager"], rid, "sm_approve")
    assert r.status_code == 422
    assert "budget" in str(r.data).lower()


@pytest.mark.django_db
def test_requester_cannot_be_set_to_someone_else(staff):
    other = make_user("reporter")
    r = _api(staff["reporter"]).post("/api/v1/requisitions/create/", {
        "category": "equipment", "description": "x", "justification": "y",
        "amount": "1000.00", "requester": other.pk,
    }, format="json")
    assert r.status_code == 201
    assert str(r.data["requester"]) == str(staff["reporter"].pk)


@pytest.mark.django_db
def test_outsider_cannot_comment_on_someone_elses_requisition(staff):
    rid = _create(staff)
    stranger = make_user("presenter")
    r = _api(stranger).post(f"/api/v1/requisitions/{rid}/comment/", {"body": "hi"}, format="json")
    assert r.status_code == 404
