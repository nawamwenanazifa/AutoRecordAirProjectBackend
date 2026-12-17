"""HR module: employee types, NSSF and PAYE settings, payroll (salaries and
allowances), payment history and leave recording."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import AuditLog
from finance.models import Expense
from hr.models import EmployeeType, PayeBand, PayrollLine
from hr.services import compute_paye, create_structure
from tests.helpers import make_user

pytestmark = pytest.mark.django_db
D = Decimal


def _client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


# --- Settings ---------------------------------------------------------------

def test_seeded_defaults_exist():
    assert EmployeeType.objects.filter(name="Presenter").exists()
    assert PayeBand.objects.filter(nationality="ugandan").count() == 4
    r = _client(make_user("hr_officer")).get("/api/v1/hr/settings/")
    assert r.status_code == 200
    assert D(r.data["nssf_employee_percent"]) == 5 and r.data["official_leave_days"] == 21


@pytest.mark.parametrize("gross,expected", [
    (D("300000"), D("0")),
    (D("410000"), D("15000")),
    (D("485000"), D("33750")),
    (D("1000000"), D("188250")),
    (D("12000000"), D("33750") + D("11515000") * D("0.30") + D("2000000") * D("0.10")),
])
def test_resident_paye_bands(gross, expected):
    assert compute_paye(gross, "ugandan") == expected.quantize(D("0.01"))


def test_non_resident_pays_from_first_shilling():
    assert compute_paye(D("300000"), "non_ugandan") == D("30000.00")


def test_hr_edits_settings_and_bands_others_cannot():
    hr = make_user("hr_officer")
    r = _client(hr).patch("/api/v1/hr/settings/", {"nssf_employee_percent": "6", "official_leave_days": 28}, format="json")
    assert r.status_code == 200 and r.data["official_leave_days"] == 28
    assert _client(make_user("presenter")).patch("/api/v1/hr/settings/", {"official_leave_days": 1}, format="json").status_code == 403

    r = _client(hr).post("/api/v1/hr/paye-bands/", {
        "nationality": "ugandan", "lower_bound": "500", "upper_bound": "100", "rate_percent": "5",
    }, format="json")
    assert r.status_code == 422
    r = _client(hr).post("/api/v1/hr/paye-bands/", {
        "nationality": "ugandan", "lower_bound": "0", "upper_bound": "100", "rate_percent": "5",
    }, format="json")
    assert r.status_code == 201
    assert _client(hr).delete(f"/api/v1/hr/paye-bands/{r.data['id']}/").status_code == 204
    assert AuditLog.objects.filter(action="hr.paye_band.deleted").exists()


def test_employee_types_crud_and_in_use_guard():
    hr = make_user("hr_officer")
    c = _client(hr)
    r = c.post("/api/v1/hr/employee-types/", {"name": "News Anchor"}, format="json")
    assert r.status_code == 201
    type_id = r.data["id"]
    assert c.post("/api/v1/hr/employee-types/", {"name": "news anchor"}, format="json").status_code == 422

    emp = c.post("/api/v1/users/", {
        "first_name": "Sumayya", "last_name": "Nankwanga", "employee_type_id": type_id,
        "job_title": "Morning show host", "nationality": "ugandan",
    }, format="json")
    assert emp.status_code == 201, emp.data
    assert emp.data["employee_type_name"] == "News Anchor" and emp.data["job_title"] == "Morning show host"

    assert c.delete(f"/api/v1/hr/employee-types/{type_id}/").status_code == 422
    listed = c.get("/api/v1/users/", {"employee_type": type_id})
    assert listed.data["count"] == 1
    assert _client(make_user("presenter")).post("/api/v1/hr/employee-types/", {"name": "X"}, format="json").status_code == 403


# --- Payroll ----------------------------------------------------------------

def _employee_with_pay(hr, gross, allowance=0, nationality="ugandan"):
    emp = make_user(None, first_name="Paul", last_name=f"Kiwanuka{gross}", nationality=nationality)
    create_structure(user=emp, gross_monthly=D(gross), actor=hr, housing_allowance=D(allowance))
    return emp


def test_sheet_shows_figures_and_totals():
    hr = make_user("hr_officer")
    emp = _employee_with_pay(hr, 1000000, allowance=50000)
    r = _client(hr).get("/api/v1/hr/payroll/sheet/", {"period": "2026-12"})
    assert r.status_code == 200
    row = next(x for x in r.data["rows"] if x["employee"] == str(emp.pk))
    assert row["gross_salary"] == D("1000000.00")
    assert row["nssf"] == D("50000.00") and row["paye"] == D("188250.00")
    assert row["net_salary"] == D("761750.00") and row["allowance"] == D("50000.00")
    assert row["salary_paid"] is False
    assert _client(make_user("presenter")).get("/api/v1/hr/payroll/sheet/").status_code == 403


def test_pay_all_books_expense_and_blocks_double_payment():
    hr = make_user("hr_officer")
    a = _employee_with_pay(hr, 1000000, allowance=50000)
    b = _employee_with_pay(hr, 300000)
    c = _client(hr)
    r = c.post("/api/v1/hr/payroll/pay/", {
        "employees": [str(a.pk), str(b.pk)], "pay_type": "salaries",
        "money_source": "cash", "period": "2026-12",
    }, format="json")
    assert r.status_code == 201, r.data
    assert D(r.data["total_paid"]) == D("761750.00") + D("285000.00")
    assert D(r.data["total_allowances"]) == 0
    expense = Expense.objects.get(reference_number=r.data["expense_reference"])
    assert expense.category == "salaries" and expense.amount == D(r.data["total_paid"])

    again = c.post("/api/v1/hr/payroll/pay/", {
        "employees": [str(a.pk)], "pay_type": "all", "money_source": "cash", "period": "2026-12",
    }, format="json")
    assert again.status_code == 422 and "Kiwanuka" in again.data["error"]["message"]

    # b has no allowance: left out of an allowance run, not given a 0 line.
    allow = c.post("/api/v1/hr/payroll/pay/", {
        "employees": [str(a.pk), str(b.pk)], "pay_type": "allowances", "money_source": "bank_transfer", "period": "2026-12",
    }, format="json")
    assert allow.status_code == 201 and D(allow.data["total_paid"]) == D("50000.00")

    sheet = c.get("/api/v1/hr/payroll/sheet/", {"period": "2026-12"}).data
    row = next(x for x in sheet["rows"] if x["employee"] == str(a.pk))
    assert row["salary_paid"] and row["allowance_paid"]

    history = c.get("/api/v1/hr/payroll/")
    assert history.status_code == 200 and history.data["count"] == 2
    detail = c.get(f"/api/v1/hr/payroll/{allow.data['id']}/")
    assert len(detail.data["lines"]) == 1


def test_pay_refuses_inactive_and_nothing_to_pay_and_presenters():
    hr = make_user("hr_officer")
    nobody = make_user(None, first_name="No", last_name="Salary")
    r = _client(hr).post("/api/v1/hr/payroll/pay/", {
        "employees": [str(nobody.pk)], "pay_type": "all", "money_source": "cash",
    }, format="json")
    assert r.status_code == 422 and not PayrollLine.objects.exists()

    gone = _employee_with_pay(hr, 500000)
    gone.is_active_staff = False
    gone.save()
    r = _client(hr).post("/api/v1/hr/payroll/pay/", {
        "employees": [str(gone.pk)], "pay_type": "all", "money_source": "cash",
    }, format="json")
    assert r.status_code == 422

    r = _client(make_user("presenter")).post("/api/v1/hr/payroll/pay/", {
        "employees": [str(gone.pk)], "pay_type": "all", "money_source": "cash",
    }, format="json")
    assert r.status_code == 403


# --- Leaves -----------------------------------------------------------------

def test_hr_records_leave_and_balances_count_it():
    hr = make_user("hr_officer")
    emp = make_user(None, first_name="Jalia", last_name="Namukose")
    start = timezone.localdate() + timedelta(days=10)
    r = _client(hr).post("/api/v1/hr/leaves/record/", {
        "user": str(emp.pk), "leave_type": "annual",
        "start_date": str(start), "end_date": str(start + timedelta(days=4)),
    }, format="json")
    assert r.status_code == 201 and r.data["status"] == "approved"

    year = start.year
    bal = _client(hr).get("/api/v1/hr/leaves/balances/", {"year": year}).data
    row = next(x for x in bal["rows"] if x["employee"] == str(emp.pk))
    expected = min(start + timedelta(days=4), date(year, 12, 31)) - start
    assert row["taken"] == expected.days + 1 and row["remaining"] == 21 - row["taken"]

    own = _client(hr).post("/api/v1/hr/leaves/record/", {
        "user": str(hr.pk), "leave_type": "annual", "start_date": str(start), "end_date": str(start),
    }, format="json")
    assert own.status_code in (403, 422)


def test_staff_cannot_request_leave_for_someone_else():
    presenter = make_user("presenter")
    other = make_user("presenter")
    start = timezone.localdate() + timedelta(days=3)
    r = _client(presenter).post("/api/v1/hr/leaves/request/", {
        "user": str(other.pk), "leave_type": "annual", "start_date": str(start),
        "end_date": str(start), "reason": "x",
    }, format="json")
    assert r.status_code == 403
