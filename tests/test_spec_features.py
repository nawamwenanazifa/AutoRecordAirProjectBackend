"""The features listed in spec sections 2.A to 2.D that had gaps:
audit-ready reports, budgets, program edits, presenters, departments
and staff activity."""
from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Department
from core.models import AuditLog
from finance.models import Expense, Refund, RefundStatus
from tests.helpers import make_invoice, make_program, make_user, pay

pytestmark = pytest.mark.django_db

AUDIT = "/api/v1/reports/financial/audit-reports/"
PERIODIC = "/api/v1/reports/financial/periodic/"


def api_for(user):
    api = APIClient()
    api.force_authenticate(user)
    return api


def make_client(name="Acme Ltd"):
    from clients.models import Client

    return Client.objects.create(client_type="company", company_name=name, phone_number="+256772123456")


def department(name):
    return Department.objects.get_or_create(name=name, defaults={"code": name[:3].upper() + "X"})[0]


def at(day):
    return timezone.make_aware(datetime(day.year, day.month, day.day, 12))


def paid_on(day, amount, *, method="cash", client=None, **invoice_fields):
    invoice = make_invoice(client or make_client(), amount=amount)
    for field, value in invoice_fields.items():
        setattr(invoice, field, value)
    invoice.issued_at = at(day)
    invoice.save()
    payment = pay(invoice, amount, recorder=make_user("reception"), confirmer=make_user("finance"))
    payment.received_at, payment.method = at(day), method
    payment.save()
    return payment


def expense(day, amount, **fields):
    return Expense.objects.create(
        reference_number=f"EXP-T-{Expense.all_objects.count()}", category=fields.pop("category", "utilities"),
        description="x", paid_to="y", amount=Decimal(amount), incurred_on=day, **fields,
    )


def refund(payment, amount, day):
    row = Refund.objects.create(payment=payment, amount=Decimal(amount), reason="r", status=RefundStatus.PROCESSED)
    Refund.objects.filter(pk=row.pk).update(updated_at=at(day))


@pytest.fixture
def finance_api():
    return api_for(make_user("finance"))


def test_audit_reports_agree_with_each_other(finance_api):
    sales, news = department("Sales"), department("News desk")
    program = make_program()
    program.department = news
    program.save()

    paid_on(date(2026, 2, 27), "1000.00")  # before the period: opening balance
    paid_on(date(2026, 3, 1), "50000.00", program=program)
    direct = paid_on(date(2026, 3, 31), "30000.00", method="mobile_money", department=sales, program=program)
    refund(direct, "5000.00", date(2026, 3, 31))
    expense(date(2026, 3, 31), "20000.00", department=news)
    paid_on(date(2026, 4, 1), "999.00")  # after the period
    make_invoice(make_client("Never Paid"), amount="7000.00")

    r = finance_api.get(AUDIT, {"start": "2026-03-01", "end": "2026-03-31"})
    assert r.status_code == 200, r.data
    d = r.data

    # Both end days are included.
    assert [row["date"] for row in d["daily_cash"]] == [date(2026, 3, 1), date(2026, 3, 31)]
    first, last = d["daily_cash"]
    assert (first["cash"], first["total_in"], first["balance"]) == ("50000.00", "50000.00", "51000.00")
    assert (last["mobile_money"], last["refunds"], last["expenses"], last["net"]) == (
        "30000.00", "5000.00", "20000.00", "5000.00",
    )

    assert d["revenue_by_program"][0] == {
        "program_id": str(program.pk), "name": program.name, "payments": 2,
        "received": "80000.00", "refunds": "5000.00", "revenue": "75000.00",
    }
    # The invoice's own department wins over the program's.
    assert [(x["name"], x["revenue"], x["expenses"], x["net"]) for x in d["revenue_by_department"]] == [
        ("News desk", "50000.00", "20000.00", "30000.00"), ("Sales", "25000.00", "0.00", "25000.00"),
    ]
    assert {m["method"]: m["total"] for m in d["payment_methods"]} == {
        "cash": "50000.00", "bank_transfer": "0.00", "mobile_money": "30000.00", "cheque": "0.00",
    }
    flow = d["cash_flow"]
    assert (flow["opening_balance"], flow["net"], flow["closing_balance"]) == ("1000.00", "55000.00", "56000.00")
    assert flow["closing_balance"] == last["balance"]
    assert d["profit_and_loss"]["net_profit"] == 55000.0
    assert d["profit_and_loss"]["revenue"] == 75000.0


def test_outstanding_balances_in_audit_reports(finance_api):
    make_invoice(make_client("Never Paid"), amount="7000.00")
    out = finance_api.get(AUDIT).data["outstanding"]
    assert out["total"] == "7000.00"
    assert [(c["name"], c["total"]) for c in out["clients"]] == [("Never Paid", "7000.00")]


def test_monthly_and_quarterly_reports(finance_api):
    paid_on(date(2026, 1, 31), "10000.00")
    paid_on(date(2026, 2, 1), "20000.00")
    expense(date(2026, 3, 31), "5000.00")
    paid_on(date(2026, 12, 31), "40000.00")
    paid_on(date(2025, 12, 31), "777.00")

    months = finance_api.get(PERIODIC, {"year": 2026}).data
    assert len(months["rows"]) == 12
    assert [months["rows"][i]["revenue"] for i in (0, 1, 2, 11)] == ["10000.00", "20000.00", "0.00", "40000.00"]

    quarters = finance_api.get(PERIODIC, {"year": 2026, "by": "quarter"}).data
    q1 = quarters["rows"][0]
    assert (q1["start"], q1["end"]) == (date(2026, 1, 1), date(2026, 3, 31))
    assert (q1["invoiced"], q1["revenue"], q1["expenses"], q1["net"]) == (
        "30000.00", "30000.00", "5000.00", "25000.00",
    )
    assert quarters["totals"] == months["totals"]
    assert quarters["totals"]["net"] == "65000.00"


@pytest.mark.parametrize("url,params", [
    (AUDIT, {"start": "yesterday"}), (AUDIT, {"start": "2026-02-30"}),
    (AUDIT, {"start": "2026-03-02", "end": "2026-03-01"}),
    (PERIODIC, {"year": "abc"}), (PERIODIC, {"by": "week"}),
])
def test_bad_periods_are_refused(finance_api, url, params):
    assert finance_api.get(url, params).status_code == 400


def test_station_finances_are_not_open_to_every_user():
    for role in ("presenter", "programs_director", "reception"):
        api = api_for(make_user(role))
        assert api.get(AUDIT).status_code == 403
        assert api.get(PERIODIC).status_code == 403
        # Used to answer any signed-in user, clients included.
        assert api.get("/api/v1/programs/reports/financial-summary/").status_code == 404


def test_income_statement_for_a_period(finance_api):
    paid_on(date(2026, 3, 10), "10000.00")
    expense(date(2026, 3, 11), "2000.00", category="marketing")
    expense(date(2026, 4, 1), "500.00")
    r = finance_api.get("/api/v1/finance/reports/income-statement/", {"start": "2026-03-01", "end": "2026-03-31"})
    assert (r.data["revenue"], r.data["cost_of_sales"], r.data["operating_expenses"]) == (10000.0, 2000.0, 0.0)
    assert finance_api.get("/api/v1/finance/reports/income-statement/").data["net_profit"] == 7500.0


def test_client_statement_shows_refunds_and_skips_cancelled_invoices(finance_api):
    client = make_client()
    payment = paid_on(date(2026, 3, 1), "10000.00", client=client)
    refund(payment, "4000.00", date(2026, 3, 5))
    cancelled = make_invoice(client, amount="9999.00")
    cancelled.status = "cancelled"
    cancelled.save()

    ledger = finance_api.get(f"/api/v1/finance/reports/client-ledger/{client.pk}/").data["ledger"]
    assert [row["type"] for row in ledger] == ["invoice", "payment", "refund"]
    assert ledger[1]["reference"] == payment.receipt_number
    assert ledger[-1]["balance"] == 4000.0


def test_budget_is_created_and_tracked(finance_api):
    today = timezone.localdate()
    dept = department("Sales")
    body = {
        "name": "Sales", "amount": "100000", "department": str(dept.pk),
        "period_start": today - timedelta(days=5), "period_end": today + timedelta(days=5),
    }
    r = finance_api.post("/api/v1/finance/budgets/create/", body, format="json")
    assert r.status_code == 201, r.data
    r = finance_api.post("/api/v1/finance/budgets/create/", {**body, "name": "Station", "department": None}, format="json")
    assert r.status_code == 201, r.data

    expense(today, "30000.00", department=dept)
    expense(today, "10000.00")
    expense(today - timedelta(days=6), "5000.00", department=dept)

    rows = {b["name"]: b for b in finance_api.get("/api/v1/finance/budgets/").data["results"]}
    assert (rows["Sales"]["spent"], rows["Sales"]["remaining"]) == ("30000.00", "70000.00")
    # No department means the whole station.
    assert (rows["Station"]["spent"], rows["Station"]["remaining"]) == ("40000.00", "60000.00")


def test_expense_records_department_and_payment_method(finance_api):
    dept = department("Sales")
    r = finance_api.post("/api/v1/finance/expenses/record/", {
        "category": "transport", "description": "Fuel", "paid_to": "Shell", "amount": "5000",
        "incurred_on": "2026-03-01", "department": str(dept.pk), "payment_method": "cash",
    }, format="json")
    assert r.status_code == 201, r.data
    assert (r.data["department_name"], r.data["payment_method_display"]) == ("Sales", "Cash")

    row = finance_api.get("/api/v1/finance/reports/cashbook/").data[0]
    assert (row["cash_out"], row["bank_out"]) == (5000.0, 0)

    other = department("News desk")
    r = finance_api.patch(f"/api/v1/finance/expenses/{r.data['id']}/edit/", {"department": str(other.pk)}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["department_name"] == "News desk"


def test_invoice_records_program_and_department():
    program, dept = make_program(), department("Sales")
    today = timezone.localdate()
    r = api_for(make_user("accountant")).post("/api/v1/finance/invoices/issue/", {
        "client": str(make_client().pk), "category": "sponsorship", "amount": "5000",
        "period_start": today, "period_end": today, "program": str(program.pk), "department": str(dept.pk),
    }, format="json")
    assert r.status_code == 201, r.data
    assert (r.data["program_name"], r.data["department_name"]) == (program.name, "Sales")


def test_program_price_edit_is_audited():
    program = make_program()
    api = api_for(make_user("programs_director"))
    r = api.patch(f"/api/v1/programs/{program.pk}/", {"amount": "150000", "frequency": "daily"}, format="json")
    assert r.status_code == 200, r.data
    log = AuditLog.objects.get(action="program.updated")
    assert log.extra["changes"] == {"amount": "100000.00 -> 150000.00"}

    assert api_for(make_user("reception")).patch(f"/api/v1/programs/{program.pk}/", {"amount": "1"}).status_code == 403


def test_presenter_can_be_added_to_and_removed_from_a_program():
    program, presenter = make_program(), make_user("presenter", first_name="Jane", last_name="Doe")
    api = api_for(make_user("programs_director"))
    base = "/api/v1/programs/presenter-assignments/"
    r = api.post(f"{base}assign/", {"program": str(program.pk), "presenter": presenter.pk}, format="json")
    assert r.status_code == 201, r.data
    rows = api.get(base, {"program": str(program.pk)}).data["results"]
    assert [row["presenter_name"] for row in rows] == ["Jane Doe"]
    assert api.post(f"{base}{rows[0]['id']}/remove/").status_code == 200
    assert api.get(base, {"program": str(program.pk)}).data["results"] == []


def test_department_list_shows_head_and_staff_count():
    dept, head = department("Sales"), make_user("presenter", first_name="Jane", last_name="Doe")
    dept.head = head
    dept.save()
    make_user("presenter", department=dept)
    make_user("presenter", department=dept, is_active_staff=False)
    rows = api_for(make_user("hr_officer")).get("/api/v1/departments/", {"page_size": 100}).data["results"]
    row = next(r for r in rows if r["name"] == "Sales")
    assert (row["head_name"], row["staff_count"]) == ("Jane Doe", 1)


def test_hr_reads_staff_activity_but_not_the_audit_trail():
    api = api_for(make_user("hr_officer"))
    assert api.get("/api/v1/logs/staff-activity/").status_code == 200
    assert api.get("/api/v1/logs/audit/").status_code == 403
    assert api_for(make_user("presenter")).get("/api/v1/logs/staff-activity/").status_code == 403


def test_staff_activity_says_what_was_done():
    officer = make_user("reception")
    api = APIClient()
    r = api.post("/api/v1/auth/login/", {"username": officer.username, "password": "StrongPass!234"}, format="json")
    assert r.status_code == 200, r.data
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
    body = {"client_type": "company", "company_name": "Acme Ltd", "phone_number": "+256772123456"}
    assert api.post("/api/v1/clients/", body, format="json").status_code == 201
    assert api.post("/api/v1/auth/logout/", {}, format="json", HTTP_X_REQUESTED_WITH="x").status_code == 200

    rows = api_for(make_user("hr_officer")).get("/api/v1/logs/staff-activity/", {"user": officer.pk}).data["results"]
    assert [row["action"] for row in rows] == ["Signed out", "Created: clients", "Signed in"]


def test_hr_does_not_see_client_portal_activity():
    from accounts.models import Role
    from logs.models import StaffActivityLog

    customer = make_user()
    customer.role = Role.objects.get_or_create(name="client")[0]
    customer.save()
    StaffActivityLog.objects.create(user=customer, action="Created: orders")
    for role, seen in (("hr_officer", 0), ("director", 1)):
        assert api_for(make_user(role)).get("/api/v1/logs/staff-activity/").data["count"] == seen


@pytest.mark.parametrize("method,path,words", [
    ("POST", "/api/v1/finance/payments/7f7dcb5e-4c64-4f0a-9a57-0d1f0a2b3c4d/confirm/", "Confirm: payments"),
    ("POST", "/api/v1/finance/expenses/create/", "Created: expenses"),
    ("POST", "/api/v1/finance/expenses/record/", "Record: expenses"),
    ("PATCH", "/api/v1/employees/12/", "Updated: employees"),
    ("DELETE", "/api/v1/clients/contacts/12/", "Deleted: contacts"),
    ("POST", "/api/v1/", "Created"),
])
def test_requests_are_described_in_words(method, path, words):
    from core.middleware import describe_request

    assert describe_request(method, path) == words


def test_airtime_minutes_scheduled_and_aired():
    from programs.models import AirtimeSlot

    program, client = make_program(), make_client()
    start = timezone.now() - timedelta(days=1)
    for minutes, aired in ((30, True), (15, False)):
        AirtimeSlot.objects.create(
            program=program, client=client, scheduled_start=start,
            scheduled_end=start + timedelta(minutes=minutes), completion_logged_at=start if aired else None,
        )
    d = api_for(make_user("station_manager")).get("/api/v1/reports/operational/airtime-utilization/").data
    assert (d["scheduled_minutes"], d["aired_minutes"], d["slot_count"]) == (45, 30, 2)
    assert d["by_program"] == [
        {"program": program.name, "slot_count": 2, "scheduled_minutes": 45.0, "aired_minutes": 30.0},
    ]


ANALYTICS = "/api/v1/reports/analytics/"


@pytest.mark.parametrize("role,allowed", [
    ("director", True), ("accountant", True), ("finance", True), ("station_manager", True),
    ("programs_director", True), ("reception", False), ("presenter", False), ("hr_officer", False),
])
def test_who_sees_the_analytics(role, allowed):
    assert api_for(make_user(role)).get(ANALYTICS).status_code == (200 if allowed else 403)


def test_analytics_figures():
    from programs.models import AirtimeSlot

    news = department("News desk")
    program, client, big = make_program(), make_client(), make_client("Big Spender")
    program.department = news
    program.save()
    paid_on(date(2026, 2, 10), "20000.00", client=client)
    paid_on(date(2026, 3, 1), "10000.00", client=client, program=program)
    payment = paid_on(date(2026, 3, 31), "40000.00", client=big, program=program)
    refund(payment, "10000.00", date(2026, 3, 31))
    expense(date(2026, 3, 5), "15000.00", department=news)

    host = make_user("presenter", first_name="Jane", last_name="Doe")
    # Monday 2 and Tuesday 3 March, then the next Monday; 1 April is outside.
    for day, aired in ((date(2026, 3, 2), True), (date(2026, 3, 3), False), (date(2026, 3, 9), True), (date(2026, 4, 1), True)):
        AirtimeSlot.objects.create(
            program=program, client=client, presenter=host, scheduled_start=at(day),
            scheduled_end=at(day) + timedelta(minutes=20), completion_logged_at=at(day) if aired else None,
        )

    d = api_for(make_user("programs_director")).get(ANALYTICS, {"start": "2026-03-01", "end": "2026-03-31"}).data
    assert [(r["date"], r["slots"], r["programs"]) for r in d["scheduled_per_week"]] == [
        (date(2026, 3, 2), 2, 1), (date(2026, 3, 9), 1, 1),
    ]
    assert len(d["scheduled_per_day"]) == 3
    assert (d["airtime"]["scheduled_minutes"], d["airtime"]["aired_minutes"]) == (60, 40)
    assert d["airtime"]["period_minutes"] == 31 * 24 * 60
    assert d["presenters"] == [
        {"presenter_id": str(host.pk), "name": "Jane Doe", "slots": 3, "aired": 2, "minutes": 60.0},
    ]
    assert [(p["name"], p["revenue"]) for p in d["top_programs"]] == [(program.name, "40000.00")]
    assert [(c["name"], c["revenue"]) for c in d["top_clients"]] == [("Big Spender", "30000.00"), ("Acme Ltd", "10000.00")]
    trend = d["revenue_trend"]
    assert len(trend) == 12
    assert (trend[-1]["month"], trend[-1]["revenue"], trend[-1]["growth_pct"]) == (date(2026, 3, 1), "40000.00", 100.0)
    assert (trend[-2]["revenue"], trend[-2]["growth_pct"]) == ("20000.00", None)
    row = d["department_cost_vs_revenue"][0]
    assert (row["name"], row["revenue"], row["expenses"], row["net"]) == ("News desk", "40000.00", "15000.00", "25000.00")
