"""Smaller points of the specification: requisition review and budgets,
foreign money, client standing, presenters' own programs and department
performance."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from accounts.models import Department
from clients.constants import ClientStatus
from clients.tests.factories import ClientFactory
from finance.models import Expense
from notifications.models import Notification
from products.models import Enrollment, Product
from tests.helpers import make_invoice, make_program, make_user, pay
from tests.test_requisition_chain import _api, _create, _step
from tests.test_requisition_controls import _budget

pytestmark = pytest.mark.django_db

REQS = "/api/v1/requisitions/"


@pytest.fixture
def staff(db):
    roles = ["reporter", "finance", "station_manager", "director", "accountant", "reception", "presenter"]
    return {r: make_user(r) for r in roles}


def _body(**changes):
    return {
        "category": "equipment", "description": "New studio microphone", "justification": "Old one failed",
        "amount": "250000.00", **changes,
    }


def _under_review(staff, **kwargs):
    rid = _create(staff, **kwargs)
    _step(staff["reporter"], rid, "submit")
    assert _step(staff["finance"], rid, "finance_receive").status_code == 200
    return rid


# --- Finance's review ----------------------------------------------------------

def test_finance_recommendation_reaches_the_station_manager(staff):
    rid = _under_review(staff)
    r = _step(staff["finance"], rid, "finance_forward_to_sm", recommendation="reject")
    assert r.status_code == 422 and "why" in str(r.data)
    r = _step(staff["finance"], rid, "finance_forward_to_sm", recommendation="reject", comment="Too dear")
    assert r.status_code == 200, r.data
    assert r.data["finance_recommendation_display"] == "Recommends rejection"
    assert r.data["status_history"][-1]["reason"] == "Recommends rejection: Too dear"
    note = Notification.objects.get(recipient=staff["station_manager"], entity_id=str(rid))
    assert "recommends rejection" in note.message
    # Only advice: the Station Manager can still approve.
    assert _step(staff["station_manager"], rid, "sm_approve").status_code == 200


def test_finance_returns_a_request_and_the_chain_starts_over(staff):
    rid = _under_review(staff)
    assert _step(staff["finance"], rid, "finance_return").status_code == 422
    assert _step(staff["reporter"], rid, "finance_return", reason="x").status_code == 403
    _step(staff["finance"], rid, "finance_forward_to_sm", recommendation="approve")
    assert _step(staff["finance"], rid, "finance_return", reason="Late").status_code == 422
    _step(staff["station_manager"], rid, "sm_decline", reason="No quotation")

    r = _step(staff["finance"], rid, "finance_return", reason="Attach a quotation.")
    assert r.status_code == 200, r.data
    assert (r.data["status"], r.data["with_whom"]) == ("draft", "Requester")
    assert r.data["station_manager"] is None and r.data["finance_recommendation"] == ""
    assert Notification.objects.filter(
        recipient=staff["reporter"], entity_id=str(rid), message__contains="Attach a quotation.",
    ).exists()

    url = f"{REQS}{rid}/update_draft/"
    assert _api(staff["reporter"]).patch(url, {"justification": "Quotation attached"}, format="json").status_code == 200
    assert _step(staff["reporter"], rid, "submit").status_code == 200


def test_same_request_from_a_colleague_has_to_be_confirmed(staff):
    rid = _create(staff)
    api = _api(staff["presenter"])
    assert api.post(f"{REQS}create/", _body(), format="json").status_code == 201  # the other is only a draft
    _step(staff["reporter"], rid, "submit")

    api = _api(staff["reception"])
    r = api.post(f"{REQS}create/", _body(), format="json")
    assert r.status_code == 409 and r.data["error"]["code"] == "REQUISITION_POSSIBLE_DUPLICATE"
    assert "REQ-" in r.data["error"]["message"]
    assert api.post(f"{REQS}create/", _body(confirm_duplicate=True), format="json").status_code == 201


# --- budgets -------------------------------------------------------------------

def test_the_chosen_budget_is_the_one_checked(staff):
    dept = Department.objects.create(name="Technical", code="TEC")
    small, big = _budget("100000", dept), _budget("900000", dept)
    small.name, big.name = "Repairs", "Equipment"
    small.save(), big.save()
    rows = _api(staff["reporter"]).get(f"{REQS}budgets/").data
    assert {r["name"] for r in rows} == {"Repairs", "Equipment"} and "amount" not in rows[0]

    def ask(budget, description):
        r = _api(staff["reporter"]).post(f"{REQS}create/", _body(
            budget=str(budget.pk), department=str(dept.pk), description=description,
        ), format="json")
        assert r.status_code == 201, r.data
        assert r.data["budget_line"] == budget.name
        rid = r.data["id"]
        for role, step in (("reporter", "submit"), ("finance", "finance_receive"), ("finance", "finance_forward_to_sm")):
            _step(staff[role], rid, step)
        return rid

    rid = ask(small, "Cable")
    check = _api(staff["station_manager"]).get(f"{REQS}{rid}/").data["budget_check"]
    assert check == [{"name": "Repairs", "fits": False}]
    r = _step(staff["station_manager"], rid, "sm_approve")
    assert r.status_code == 422 and "Repairs" in str(r.data)
    assert _step(staff["station_manager"], ask(big, "Mixer"), "sm_approve").status_code == 200


def test_reviewers_see_when_no_budget_covers_a_request(staff):
    rid = _under_review(staff)
    assert _api(staff["finance"]).get(f"{REQS}{rid}/").data["budget_check"] == []


def test_only_a_running_approved_budget_can_be_chosen(staff):
    budget = _budget("100000")
    budget.period_start = budget.period_end = timezone.localdate() - timedelta(days=1)
    budget.save()
    r = _api(staff["reporter"]).post(f"{REQS}create/", _body(budget=str(budget.pk)), format="json")
    assert r.status_code == 400, r.data


# --- foreign money ---------------------------------------------------------------

def test_dollars_are_booked_in_shillings(staff):
    url = "/api/v1/finance/expenses/record/"
    body = {
        "category": "licensing", "description": "Software", "paid_to": "Vendor", "amount": "100",
        "currency": "USD", "incurred_on": str(timezone.localdate()), "payment_method": "bank_transfer",
    }
    api = _api(staff["accountant"])
    r = api.post(url, body, format="json")
    assert r.status_code == 400 and "exchange_rate" in str(r.data)
    r = api.post(url, {**body, "exchange_rate": "3650.5"}, format="json")
    assert r.status_code == 201, r.data
    assert (r.data["amount"], r.data["currency"], r.data["original_amount"], r.data["original_currency"]) == (
        "365050.00", "UGX", "100.00", "USD",
    )
    r = api.patch(f"/api/v1/finance/expenses/{r.data['id']}/edit/", {"amount": "360000"}, format="json")
    assert r.status_code == 200 and r.data["original_amount"] is None


def test_dollar_requisition_is_converted_through_to_the_expense(staff):
    r = _api(staff["reporter"]).post(f"{REQS}create/", _body(amount="100", currency="USD"), format="json")
    assert r.status_code == 400
    r = _api(staff["reporter"]).post(
        f"{REQS}create/", _body(amount="100", currency="USD", exchange_rate="3700"), format="json",
    )
    rid = r.data["id"]
    assert r.data["amount_requested"] == "370000.00"
    for role, step in (
        ("reporter", "submit"), ("finance", "finance_receive"), ("finance", "finance_forward_to_sm"),
        ("station_manager", "sm_approve"), ("finance", "finance_send_to_director"), ("director", "director_authorize"),
    ):
        assert _step(staff[role], rid, step).status_code == 200
    assert _step(staff["accountant"], rid, "execute_payment", payment_reference="T1").status_code == 200
    expense = Expense.objects.get(requisition_id=rid)
    assert (expense.amount, expense.currency, expense.original_amount) == (Decimal("370000"), "UGX", Decimal("100"))


# --- client standing ---------------------------------------------------------------

@pytest.mark.parametrize("standing", [ClientStatus.SUSPENDED, ClientStatus.BLACKLISTED])
def test_no_new_order_or_invoice_for_a_client_out_of_standing(staff, standing):
    client = ClientFactory(status=standing)
    product = Product.objects.create(name="Spot", category="advert", default_price="50000")
    today = str(timezone.localdate())
    order = {"client": str(client.pk), "product": str(product.pk), "quantity": 1, "booking_start": today,
             "booking_end": today, "times": ["10:00"]}
    r = _api(staff["reception"]).post("/api/v1/products/enrollments/", order, format="json")
    assert r.status_code == 400 and "Reactivate" in str(r.data)
    invoice = {"client": str(client.pk), "category": "advertisement", "amount": "50000",
               "period_start": today, "period_end": today}
    r = _api(staff["accountant"]).post("/api/v1/finance/invoices/issue/", invoice, format="json")
    assert r.status_code == 400 and "Reactivate" in str(r.data)

    # An order taken before can still be corrected.
    old = Enrollment.objects.create(client=client, product=product, booking_start=today, booking_end=today, times=[])
    r = _api(staff["reception"]).patch(f"/api/v1/products/enrollments/{old.pk}/", {"notes": "Called"}, format="json")
    assert r.status_code == 200, r.data


# --- presenters --------------------------------------------------------------------

def test_presenter_sees_only_their_programs_and_no_price(staff):
    mine, assigned, other = make_program(), make_program(), make_program()
    mine.presenter = staff["presenter"]
    mine.save()
    assigned.presenter_assignments.create(presenter=staff["presenter"])
    api = _api(staff["presenter"])
    rows = api.get("/api/v1/programs/").data["results"]
    assert {r["id"] for r in rows} == {str(mine.pk), str(assigned.pk)}
    assert {r["amount"] for r in rows} == {None}
    assert api.get(f"/api/v1/programs/{other.pk}/").status_code == 404
    rows = _api(staff["reception"]).get("/api/v1/programs/").data["results"]
    assert len(rows) == 3 and rows[0]["amount"]


# --- department performance -----------------------------------------------------------

def test_department_performance_includes_money(staff):
    sales = Department.objects.create(name="Sales", code="SAL")
    invoice = make_invoice(ClientFactory())
    invoice.department = sales
    invoice.save()
    pay(invoice, "100000.00", recorder=staff["reception"], confirmer=staff["finance"])
    today = timezone.localdate()
    Expense.objects.create(
        reference_number="EXP-1", category="other", description="x", paid_to="y", amount="30000",
        incurred_on=today, department=sales,
    )
    r = _api(staff["director"]).get(
        "/api/v1/reports/operational/department-performance/", {"start": str(today), "end": str(today)},
    )
    assert r.status_code == 200 and "data" in r.data, r.data
    row = next(d for d in r.data["data"] if d["department_name"] == "Sales")
    assert (row["revenue"], row["expenses"], row["net"]) == ("100000.00", "30000.00", "70000.00")
