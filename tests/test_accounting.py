"""General ledger, trial balance and balance sheet (spec §1 "all accounting reports")."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from clients.tests.factories import ClientFactory
from finance.accounts import BANK, CASH, PAYABLES, PETTY_CASH, RECEIVABLES
from finance.models import Expense, PettyCashFund, Refund, RefundStatus
from tests.helpers import make_invoice, make_user, pay
from tests.test_requisition_chain import _api
from tests.test_requisition_controls import _pay, _to_director

pytestmark = pytest.mark.django_db

REPORTS = "/api/v1/reports/"
JOURNALS = "/api/v1/finance/journals/"


@pytest.fixture
def staff(db):
    roles = [
        "reporter", "finance", "finance_manager", "station_manager", "director", "accountant", "reception", "presenter",
    ]
    return {r: make_user(r) for r in roles}


def _get(staff, name, **params):
    r = _api(staff["accountant"]).get(f"{REPORTS}{name}/", params)
    assert r.status_code == 200, r.data
    return r.data


def _trial(staff, **params):
    data = _get(staff, "trial-balance", **params)
    assert data["total_debit"] == data["total_credit"]
    return {r["code"]: Decimal(r["debit"]) - Decimal(r["credit"]) for r in data["rows"]}


def _expense(amount, day=None, **extra):
    n = Expense.objects.count() + 1
    return Expense.objects.create(**{
        "reference_number": f"EXP-T-{n}", "category": "transport", "description": "Fuel", "paid_to": "Shell",
        "amount": Decimal(amount), "incurred_on": day or timezone.localdate(), "payment_method": "cash", **extra,
    })


def _sheet_balances(staff, **params):
    sheet = _get(staff, "balance-sheet", **params)
    assert sheet["total_assets"] == sheet["total_liabilities_and_equity"]
    return sheet


def test_every_kind_of_record_lands_in_the_right_accounts(staff):
    invoice = make_invoice(ClientFactory(), amount="500000.00")
    payment = pay(invoice, "300000.00", recorder=staff["reception"], confirmer=staff["finance"])
    _expense("40000")
    Refund.objects.create(payment=payment, amount=Decimal("20000"), reason="x", status=RefundStatus.PROCESSED)
    PettyCashFund.objects.create(custodian=staff["reception"], float_amount=50000, balance=50000)
    fund = PettyCashFund.objects.get()
    r = _api(staff["finance"]).post(f"/api/v1/finance/petty-cash-funds/{fund.pk}/add_expense/", {
        "amount": "5000", "description": "Tea", "date": str(timezone.localdate()),
    }, format="json")
    assert r.status_code == 200, r.data
    _to = _to_director(staff, amount="60000.00")
    from tests.test_requisition_chain import _step
    assert _step(staff["director"], _to, "director_authorize").status_code == 200

    net = _trial(staff)
    assert net[RECEIVABLES] == 200000
    assert net[CASH] == 300000 - 40000 - 20000 - 50000
    assert net[PETTY_CASH] == 45000
    assert net[PAYABLES] == -60000
    sheet = _sheet_balances(staff)
    # 500,000 earned less 20,000 refunded, 40,000 fuel, 5,000 tea and 60,000 owed.
    assert sheet["equity"][-1] == {"code": "", "name": "Profit for this year", "amount": "375000.00"}
    assert sheet["has_opening_balances"] is False


def test_paying_a_requisition_clears_what_was_owed(staff):
    _pay(staff, _to_director(staff, amount="60000.00"), payment_method="bank_transfer")
    net = _trial(staff)
    assert PAYABLES not in net and net[BANK] == -60000


def test_ledger_carries_the_balance_forward(staff):
    today = timezone.localdate()
    _expense("10000", today - timedelta(days=3))
    _expense("5000", today)
    data = _get(staff, "general-ledger", start=str(today), end=str(today), account=CASH)
    (cash,) = data["accounts"]
    assert (cash["opening_balance"], cash["closing_balance"]) == ("-10000.00", "-15000.00")
    assert [(line["credit"], line["balance"]) for line in cash["lines"]] == [("5000.00", "-15000.00")]
    assert _api(staff["accountant"]).get(f"{REPORTS}general-ledger/", {"account": "9"}).status_code == 400


def test_last_years_profit_moves_to_equity(staff):
    today = timezone.localdate()
    _expense("10000", today - timedelta(days=30))
    _expense("5000", today)
    sheet = _sheet_balances(staff, year_start=str(today - timedelta(days=1)))
    assert [(e["name"], e["amount"]) for e in sheet["equity"]] == [
        ("Profit kept from earlier years", "-10000.00"), ("Loss for this year", "-5000.00"),
    ]


def test_journal_counts_once_someone_else_approves_it(staff):
    today = str(timezone.localdate())
    api = _api(staff["finance_manager"])
    body = {"date": today, "description": "Opening balances", "lines": [
        {"account": BANK, "debit": "1000000"}, {"account": "1500", "debit": "4000000"},
        {"account": "3000", "credit": "4999999"},
    ]}
    r = api.post(JOURNALS, body, format="json")
    assert r.status_code == 400 and "does not balance" in str(r.data)
    body["lines"][2]["credit"] = "5000000"
    r = api.post(JOURNALS, body, format="json")
    assert r.status_code == 201, r.data
    url = f"{JOURNALS}{r.data['id']}/approve/"
    assert api.post(url).status_code == 422
    assert _api(staff["accountant"]).post(url).status_code == 403
    assert _trial(staff) == {}
    assert _api(staff["director"]).post(url).status_code == 200
    assert _api(staff["director"]).post(url).status_code == 409
    sheet = _sheet_balances(staff)
    assert sheet["total_assets"] == "5000000.00" and sheet["has_opening_balances"] is True


def test_books_are_for_finance_only(staff):
    for path in (f"{REPORTS}general-ledger/", f"{REPORTS}trial-balance/", f"{REPORTS}balance-sheet/", JOURNALS):
        assert _api(staff["presenter"]).get(path).status_code == 403
