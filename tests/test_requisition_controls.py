"""Requisition safeguards, finance link, reports and audit readiness
(Requisition spec §6 and §8 to §11)."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from accounts.models import Department
from core.models import AuditLog
from finance.constants import BudgetStatus
from finance.models import Budget, Expense
from notifications.models import Notification
from requisitions.models import Requisition
from tests.helpers import make_user
from tests.test_requisition_chain import _api, _create, _step

pytestmark = pytest.mark.django_db

SETTINGS = "/api/v1/requisitions/settings/"
REPORTS = "/api/v1/reports/requisitions/"


@pytest.fixture
def staff(db):
    roles = ["reporter", "finance", "finance_manager", "station_manager", "director", "accountant"]
    return {r: make_user(r) for r in roles}


def _limit(staff, amount):
    r = _api(staff["director"]).patch(SETTINGS, {"extra_approval_amount": amount}, format="json")
    assert r.status_code == 200, r.data


def _to_director(staff, **kwargs):
    rid = _create(staff, **kwargs)
    for role, action in (
        ("reporter", "submit"), ("finance", "finance_receive"), ("finance", "finance_forward_to_sm"),
        ("station_manager", "sm_approve"), ("finance", "finance_send_to_director"),
    ):
        r = _step(staff[role], rid, action)
        assert r.status_code == 200, r.data
    return rid


def _pay(staff, rid, **body):
    assert _step(staff["director"], rid, "director_authorize").status_code == 200
    r = _step(staff["accountant"], rid, "execute_payment", payment_reference="CHQ-1", **body)
    assert r.status_code == 200, r.data
    return r


def _budget(amount, department=None):
    today = timezone.localdate()
    return Budget.objects.create(
        name="Budget", department=department, amount=Decimal(amount), status=BudgetStatus.APPROVED,
        period_start=today - timedelta(days=5), period_end=today + timedelta(days=5),
    )


# ------------------------------------------------------------ large amounts

def test_no_limit_means_no_extra_approval(staff):
    rid = _to_director(staff)
    assert _api(staff["director"]).get(f"/api/v1/requisitions/{rid}/").data["needs_extra_approval"] is False
    assert _step(staff["finance_manager"], rid, "extra_approve").status_code == 422
    assert _step(staff["director"], rid, "director_authorize").status_code == 200


def test_large_amount_waits_for_the_extra_approval(staff):
    _limit(staff, "250000")
    rid = _to_director(staff)  # exactly the limit
    assert Notification.objects.filter(
        recipient=staff["finance_manager"], entity_id=str(rid), title__startswith="Large requisition",
    ).count() == 1

    r = _step(staff["director"], rid, "director_authorize")
    assert r.status_code == 422 and "extra approval" in str(r.data)
    assert _api(staff["reporter"]).get(f"/api/v1/requisitions/{rid}/").data["with_whom"] == "Extra approver"
    assert _api(staff["director"]).get("/api/v1/requisitions/").data["results"][0]["with_whom"] == "Extra approver"

    r = _step(staff["finance_manager"], rid, "extra_approve", comment="Checked the quotes")
    assert r.status_code == 200, r.data
    assert r.data["extra_approver"] == staff["finance_manager"].pk and r.data["with_whom"] == "Director"
    assert r.data["comments"][-1]["body"] == "Checked the quotes"
    assert AuditLog.objects.filter(entity_id=str(rid), action="requisition.extra_approved").exists()
    assert _step(staff["finance_manager"], rid, "extra_approve").status_code == 422  # once only
    assert _step(staff["director"], rid, "director_authorize").status_code == 200


def test_small_amount_is_not_held_up(staff):
    _limit(staff, "250001")
    assert _step(staff["director"], _to_director(staff), "director_authorize").status_code == 200


def test_extra_approval_must_come_from_someone_new(staff):
    _limit(staff, "1000")
    rid = _to_director(staff)
    director = _api(staff["director"])
    # The Director may be given the right, but cannot then authorize as well.
    for role in ("finance", "station_manager", "director"):
        director.post("/api/v1/permissions/roles/toggle/", {
            "role": role, "code": "requisition.extra_approve", "granted": True,
        }, format="json")
    assert _step(staff["finance"], rid, "extra_approve").status_code == 422
    assert _step(staff["station_manager"], rid, "extra_approve").status_code == 422
    assert _step(staff["director"], rid, "extra_approve").status_code == 200
    assert _step(staff["director"], rid, "director_authorize").status_code == 422
    assert _step(make_user("director"), rid, "director_authorize").status_code == 200


def test_only_the_right_people_approve_and_set_the_limit(staff):
    _limit(staff, "1000")
    rid = _to_director(staff)
    assert _step(staff["accountant"], rid, "extra_approve").status_code == 403
    for role in ("finance", "finance_manager", "station_manager", "reporter"):
        assert _api(staff[role]).patch(SETTINGS, {"extra_approval_amount": None}, format="json").status_code == 403
    assert _api(staff["reporter"]).get(SETTINGS).data["extra_approval_amount"] == "1000.00"
    for bad in ({}, {"extra_approval_amount": "0"}, {"extra_approval_amount": "-5"}, {"extra_approval_amount": "x"}):
        assert _api(staff["director"]).patch(SETTINGS, bad, format="json").status_code in (400, 422)
    _limit(staff, None)
    log = AuditLog.objects.filter(action="requisition.settings_updated").first()
    assert log.extra["extra_approval_amount"] == {"from": "1000.00", "to": None}


# ------------------------------------------------------------ budgets

def test_department_defaults_to_the_requesters_so_its_budget_is_checked(staff):
    dept = Department.objects.create(name="Technical", code="TEC")
    staff["reporter"].department = dept
    staff["reporter"].save()
    _budget("100000", dept)
    rid = _create(staff)
    assert Requisition.objects.get(pk=rid).department == dept
    for role, action in (("reporter", "submit"), ("finance", "finance_receive"), ("finance", "finance_forward_to_sm")):
        _step(staff[role], rid, action)
    assert _step(staff["station_manager"], rid, "sm_approve").status_code == 422


def test_whole_station_budget_is_checked_too(staff):
    _budget("300000")
    first = _to_director(staff)
    assert _step(staff["director"], first, "director_authorize").status_code == 200
    # 250,000 is now committed, so 100,000 more does not fit.
    second = _create(staff, amount="100000.00")
    for role, action in (("reporter", "submit"), ("finance", "finance_receive"), ("finance", "finance_forward_to_sm")):
        _step(staff[role], second, action)
    assert _step(staff["station_manager"], second, "sm_approve").status_code == 422


# ------------------------------------------------------------ payment, editing, tracking

def test_payment_method_reaches_the_expense(staff):
    rid = _to_director(staff)
    r = _pay(staff, rid, payment_method="mobile_money")
    assert r.data["payment_method_display"] == "Mobile money"
    assert Expense.objects.get(requisition_id=rid).payment_method == "mobile_money"


def test_only_the_requester_edits_a_draft(staff):
    rid = _create(staff)
    url = f"/api/v1/requisitions/{rid}/update_draft/"
    assert _api(staff["finance"]).patch(url, {"amount": "1.00"}, format="json").status_code == 422
    r = _api(staff["reporter"]).patch(url, {"amount": "99000.00", "currency": "USD"}, format="json")
    assert r.status_code == 200 and (r.data["amount_requested"], r.data["currency"]) == ("99000.00", "USD")
    dept = Department.objects.create(name="Technical", code="TEC")
    for value in (str(dept.pk), None):
        r = _api(staff["reporter"]).patch(url, {"department": value}, format="json")
        assert r.data["department"] == (dept.pk if value else None)
    _step(staff["reporter"], rid, "submit")
    assert _api(staff["reporter"]).patch(url, {"amount": "5.00"}, format="json").status_code == 422


def test_requisition_shows_who_did_what(staff):
    _limit(staff, "1000")
    rid = _to_director(staff)
    assert _api(staff["reporter"]).get(f"/api/v1/requisitions/{rid}/").data["usual_approval_days"] is None
    _step(staff["finance_manager"], rid, "extra_approve")
    _pay(staff, rid)
    d = _api(staff["reporter"]).get(f"/api/v1/requisitions/{rid}/").data
    assert (d["finance_reviewer"], d["station_manager"], d["extra_approver"], d["director"], d["payment_executed_by"]) == (
        staff["finance"].pk, staff["station_manager"].pk, staff["finance_manager"].pk,
        staff["director"].pk, staff["accountant"].pk,
    )
    for stamp in ("submitted_at", "finance_reviewed_at", "sm_decided_at", "extra_approved_at",
                  "director_decided_at", "payment_processed_at"):
        assert d[stamp], stamp
    assert d["usual_approval_days"] == 0.0


# ------------------------------------------------------------ reports

def test_requisition_reports(staff):
    tech = Department.objects.create(name="Technical", code="TEC")
    _budget("1000000", tech)
    paid = _to_director(staff, amount="250000.00", department=tech)
    Requisition.objects.filter(pk=paid).update(submitted_at=timezone.now() - timedelta(hours=6))
    _pay(staff, paid)
    _step(staff["finance"], paid, "close")
    committed = _to_director(staff, amount="100000.00", department=tech)
    _step(staff["director"], committed, "director_authorize")
    refused = _to_director(staff, amount="50000.00")
    _step(staff["director"], refused, "director_decline", reason="Not now")
    _step(staff["finance"], refused, "close")  # closed, but never approved
    _create(staff, amount="70000.00")  # draft: in no report
    waiting = _create(staff, amount="30000.00")
    _step(staff["reporter"], waiting, "submit")
    _step(staff["finance"], waiting, "finance_receive")

    today = timezone.localdate()
    d = _api(staff["station_manager"]).get(REPORTS, {"start": today - timedelta(days=1), "end": today}).data
    assert [(r["department_name"], r["count"], r["declined"], r["total_amount"], r["paid_amount"]) for r in d["by_department"]] == [
        ("Technical", 2, 0, 350000.0, 250000.0), ("No department set", 2, 1, 80000.0, 0.0),
    ]
    assert d["approval_rate"] == {
        "total": 4, "authorized": 2, "paid": 1, "declined": 1, "in_progress": 1,
        "approval_rate_pct": 66.7, "decline_rate_pct": 33.3,
    }
    assert d["approval_time"]["count"] == 2 and d["approval_time"]["avg_hours"] == 3.0
    assert (d["pending"]["awaiting_finance"]["count"], d["pending"]["awaiting_accountant"]["total_amount"]) == (1, 100000.0)
    assert len(d["monthly_expenditure"]) == 12
    assert (d["monthly_expenditure"][-1]["total"], d["monthly_expenditure"][-1]["count"]) == (250000.0, 1)
    assert {r["id"] for r in d["director_authorized"]} == {str(paid), str(committed)}
    budget = d["budget_utilization"][0]
    assert (budget["spent"], budget["committed"], budget["remaining"], budget["used_pct"]) == (250000.0, 100000.0, 650000.0, 35.0)
    assert d["committed_now"] == 100000.0


def test_requisition_reports_are_for_finance_and_management(staff):
    assert _api(staff["reporter"]).get(REPORTS).status_code == 403
    assert _api(staff["accountant"]).get(REPORTS).status_code == 200
    assert _api(staff["accountant"]).get(REPORTS, {"start": "soon"}).status_code == 400
