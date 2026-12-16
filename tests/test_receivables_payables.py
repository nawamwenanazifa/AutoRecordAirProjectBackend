"""
Receivables (aged debtors) and payables (what the station owes).
"""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from tests.helpers import make_invoice, make_user, pay

RECEIVABLES = "/api/v1/reports/receivables/"
PAYABLES = "/api/v1/reports/payables/"


def _api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def _client(name, phone="+256700000111"):
    from clients.constants import ClientStatus, ClientType
    from clients.models import Client

    return Client.objects.create(
        client_type=ClientType.COMPANY, company_name=name, contact_person="Someone",
        email=f"{name.split()[0].lower()}@example.test", phone_number=phone,
        status=ClientStatus.ACTIVE,
    )


def _invoice_due(client, amount, days_ago, status="issued"):
    inv = make_invoice(client, amount=amount)
    inv.status = status
    inv.issued_at = timezone.now() - timedelta(days=days_ago + 5)
    inv.due_at = timezone.localdate() - timedelta(days=days_ago)
    inv.save()
    return inv


@pytest.fixture
def people(db):
    return {r: make_user(r) for r in ["finance", "accountant", "director", "station_manager", "reception", "presenter", "reporter"]}


@pytest.mark.django_db
def test_receivables_ages_balances_after_confirmed_payments(people):
    acme = _client("Acme Ltd")
    beta = _client("Beta Traders", phone="+256700000222")

    a1 = _invoice_due(acme, "100000.00", days_ago=-5)       # not yet due
    a2 = _invoice_due(acme, "200000.00", days_ago=45)       # 31-60
    pay(a2, "50000.00", recorder=people["reception"], confirmer=people["finance"])
    _invoice_due(beta, "300000.00", days_ago=120)           # over 90
    paid = _invoice_due(beta, "40000.00", days_ago=10)
    pay(paid, "40000.00", recorder=people["reception"], confirmer=people["finance"])
    _invoice_due(beta, "999.00", days_ago=10, status="draft")      # never counted
    _invoice_due(beta, "888.00", days_ago=10, status="cancelled")  # never counted

    r = _api(people["finance"]).get(RECEIVABLES)
    assert r.status_code == 200, r.data
    s = r.data["summary"]
    assert s["total"] == "550000.00"
    assert s["overdue"] == "450000.00"
    assert s["invoice_count"] == 3
    assert s["client_count"] == 2
    assert s["buckets"] == {
        "current": "100000.00", "days_1_30": "0.00", "days_31_60": "150000.00",
        "days_61_90": "0.00", "days_over_90": "300000.00",
    }

    # Largest debtor first, with the phone to chase them on.
    first = r.data["by_client"][0]
    assert first["name"] == "Beta Traders"
    assert first["total"] == "300000.00"
    assert first["client_phone"] == "+256700000222"
    assert first["oldest_days"] == 120

    row = next(i for i in r.data["invoices"] if i["invoice_id"] == str(a2.pk))
    assert (row["paid"], row["balance"], row["bucket"]) == ("50000.00", "150000.00", "days_31_60")
    assert str(a1.pk) in {i["invoice_id"] for i in r.data["invoices"]}

    # One client only.
    r = _api(people["finance"]).get(RECEIVABLES, {"client": str(acme.pk)})
    assert r.data["summary"]["total"] == "250000.00"


@pytest.mark.django_db
def test_receivables_as_of_a_past_date_ignores_later_payments(people):
    acme = _client("Acme Ltd")
    inv = _invoice_due(acme, "100000.00", days_ago=20)
    pay(inv, "100000.00", recorder=people["reception"], confirmer=people["finance"])

    assert _api(people["finance"]).get(RECEIVABLES).data["summary"]["total"] == "0.00"

    yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
    r = _api(people["finance"]).get(RECEIVABLES, {"as_of": yesterday})
    assert r.data["summary"]["total"] == "100000.00"
    assert r.data["invoices"][0]["days"] == 19


@pytest.mark.django_db
def test_outstanding_balances_subtract_payments(people):
    acme = _client("Acme Ltd")
    inv = _invoice_due(acme, "100000.00", days_ago=3)
    pay(inv, "30000.00", recorder=people["reception"], confirmer=people["finance"])
    r = _api(people["finance"]).get("/api/v1/reports/financial/outstanding-balances/")
    assert r.data["data"] == [{"client_id": str(acme.pk), "client_name": "Acme Ltd", "outstanding_total": 70000.0}]


def _requisition(people, amount, payee=""):
    api = _api(people["reporter"])
    body = {"category": "equipment", "description": f"Mic {amount}", "justification": "Broken", "amount": amount}
    if payee:
        body["payee"] = payee
    r = api.post("/api/v1/requisitions/create/", body, format="json")
    assert r.status_code == 201, r.data
    return r.data["id"]


def _step(user, rid, action, **body):
    r = _api(user).post(f"/api/v1/requisitions/{rid}/{action}/", body, format="json")
    assert r.status_code == 200, (action, r.data)


def _authorize(people, rid):
    _step(people["reporter"], rid, "submit")
    _step(people["finance"], rid, "finance_receive")
    _step(people["finance"], rid, "finance_forward_to_sm")
    _step(people["station_manager"], rid, "sm_approve")
    _step(people["finance"], rid, "finance_send_to_director")
    _step(people["director"], rid, "director_authorize")


@pytest.mark.django_db
def test_payables_cover_authorised_unpaid_requisitions_and_refunds(people):
    from finance.models.refund_model import Refund, RefundStatus
    from requisitions.models import Requisition

    owed = _requisition(people, "250000.00", payee="Sound Gear Ltd")
    _authorize(people, owed)
    old = _requisition(people, "80000.00")
    _authorize(people, old)
    Requisition.objects.filter(pk=old).update(director_decided_at=timezone.now() - timedelta(days=40))

    paid = _requisition(people, "60000.00", payee="Sound Gear Ltd")
    _authorize(people, paid)
    _step(people["accountant"], paid, "execute_payment", payment_reference="CHQ-1")

    waiting = _requisition(people, "70000.00")
    _step(people["reporter"], waiting, "submit")

    acme = _client("Acme Ltd")
    inv = _invoice_due(acme, "100000.00", days_ago=1)
    payment = pay(inv, "100000.00", recorder=people["reception"], confirmer=people["finance"])
    Refund.objects.create(payment=payment, amount=Decimal("20000.00"), reason="Slot missed", status=RefundStatus.AUTHORIZED)
    Refund.objects.create(payment=payment, amount=Decimal("5000.00"), reason="Pending", status=RefundStatus.PENDING)

    r = _api(people["accountant"]).get(PAYABLES)
    assert r.status_code == 200, r.data
    s = r.data["summary"]
    assert s["total"] == "350000.00"
    assert s["requisitions"] == "330000.00"
    assert s["refunds"] == "20000.00"
    assert s["over_30_days"] == "80000.00"
    assert s["buckets"]["days_31_60"] == "80000.00"
    assert r.data["awaiting_approval"] == {
        "requisitions": "70000.00", "requisition_count": 1, "refunds": "5000.00", "refund_count": 1,
    }

    payees = {p["name"]: p["total"] for p in r.data["by_payee"]}
    assert payees["Sound Gear Ltd"] == "250000.00"
    assert payees["Acme Ltd"] == "20000.00"
    # No payee named: owed to the staff member who raised it.
    assert payees[people["reporter"].get_full_name() or people["reporter"].username] == "80000.00"


@pytest.mark.django_db
def test_paid_requisition_expense_is_paid_to_the_payee(people):
    from finance.models import Expense

    rid = _requisition(people, "45000.00", payee="City Electricals")
    _authorize(people, rid)
    _step(people["accountant"], rid, "execute_payment", payment_reference="CHQ-9")
    assert Expense.objects.get(requisition_id=rid).paid_to == "City Electricals"


@pytest.mark.django_db
@pytest.mark.parametrize("role,allowed", [
    ("finance", True), ("accountant", True), ("director", True), ("station_manager", True),
    ("reception", False), ("presenter", False),
])
def test_who_can_read_the_reports(people, role, allowed):
    for path in (RECEIVABLES, PAYABLES):
        code = _api(people[role]).get(path).status_code
        assert (code == 200) is allowed, (role, path, code)


@pytest.mark.django_db
def test_bad_dates_are_refused(people):
    assert _api(people["finance"]).get(RECEIVABLES, {"as_of": "soon"}).status_code == 400
    assert _api(people["finance"]).get(RECEIVABLES, {"client": "x"}).status_code == 400
