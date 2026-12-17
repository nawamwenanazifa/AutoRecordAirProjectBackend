"""
Role dashboards: /api/v1/reports/dashboard/ returns only what the user
may see, and the older station-wide counters are no longer open to
every signed-in user.
"""
from decimal import Decimal

import itertools

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from tests.helpers import make_invoice, make_user, pay

URL = "/api/v1/reports/dashboard/"
_numbers = itertools.count(1)


def _api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def _client(name="Acme Ltd"):
    from clients.constants import ClientStatus, ClientType
    from clients.models import Client

    return Client.objects.create(
        client_type=ClientType.COMPANY, company_name=name, contact_person="Someone",
        email="acme@example.test", phone_number="+256700000111", status=ClientStatus.ACTIVE,
    )


def _requisition(requester, status):
    from requisitions.models import Requisition

    return Requisition.objects.create(
        requisition_number=f"REQ-T-{next(_numbers):05d}", requester=requester, category="other", description="Fuel", justification="Generator",
        amount_requested=Decimal("50000.00"), status=status,
    )


@pytest.fixture
def people(db):
    roles = ["finance", "accountant", "director", "station_manager", "reception", "presenter", "hr_officer"]
    return {r: make_user(r) for r in roles}


@pytest.mark.django_db
def test_sections_follow_capabilities(people):
    sections = {}
    for role, user in people.items():
        r = _api(user).get(URL)
        assert r.status_code == 200, (role, r.content)
        sections[role] = set(r.json()) - {"period", "generated_at", "todos", "me"}

    assert {"finance", "clients", "programs", "hr"} <= sections["director"]
    assert "finance" in sections["finance"]
    assert "hr" not in sections["finance"]
    assert "finance" not in sections["reception"]
    assert "hr" in sections["hr_officer"] and "finance" not in sections["hr_officer"]
    assert sections["presenter"].isdisjoint({"finance", "clients", "hr", "sales"})


@pytest.mark.django_db
def test_finance_numbers_are_real(people):
    from finance.models import Expense

    inv = make_invoice(_client(), amount="300000.00")
    pay(inv, "120000.00", recorder=people["reception"], confirmer=people["finance"])
    Expense.objects.create(
        category="utilities", description="Power", paid_to="UMEME", amount=Decimal("20000.00"),
        incurred_on=timezone.localdate(), recorded_by=people["accountant"],
    )
    data = _api(people["director"]).get(URL, {"days": 7}).json()
    fin = data["finance"]
    assert fin["revenue"] == 120000.0
    assert fin["expenses"] == 20000.0
    assert fin["net"] == 100000.0
    assert fin["receivables"] == 180000.0
    assert len(fin["series"]) == 7
    assert sum(p["revenue"] for p in fin["series"]) == 120000.0
    assert fin["payment_methods"][0]["key"] == "cash"
    assert fin["top_clients"][0]["name"] == "Acme Ltd"


@pytest.mark.django_db
def test_todos_match_each_step_of_the_requisition_chain(people):
    from requisitions.constants import RequisitionStatus as S

    _requisition(people["reception"], S.SUBMITTED)
    _requisition(people["reception"], S.SENT_TO_STATION_MANAGER)
    _requisition(people["reception"], S.SENT_TO_DIRECTOR)
    _requisition(people["reception"], S.SENT_TO_DIRECTOR)

    def todos(role):
        return {t["key"]: t["count"] for t in _api(people[role]).get(URL).json()["todos"]}

    assert todos("finance")["requisitions_review"] == 1
    assert "requisitions_authorize" not in todos("finance")
    assert todos("station_manager")["requisitions_approve"] == 1
    assert todos("director")["requisitions_authorize"] == 2
    assert "requisitions_review" not in todos("director")
    assert not any(k.startswith("requisitions") for k in todos("presenter"))


@pytest.mark.django_db
def test_my_section_counts_own_items(people):
    from requisitions.constants import RequisitionStatus as S

    _requisition(people["presenter"], S.SUBMITTED)
    _requisition(people["reception"], S.SUBMITTED)
    me = _api(people["presenter"]).get(URL).json()["me"]
    assert me["requisitions_open"] == 1


@pytest.mark.django_db
def test_period_is_limited_to_known_values(people):
    data = _api(people["director"]).get(URL, {"days": "5"}).json()
    assert data["period"]["days"] == 7
    data = _api(people["director"]).get(URL, {"days": "30"}).json()
    assert data["period"]["days"] == 30
    assert len(data["finance"]["series"]) == 30


@pytest.mark.django_db
@pytest.mark.parametrize("path", [
    "/api/v1/reports/dashboard-analytics/",
    "/api/v1/reports/dashboard-stats/",
    "/api/v1/programs/reports/cashier-stats/",
])
def test_old_station_wide_counters_are_not_open_to_everyone(people, path):
    assert _api(people["presenter"]).get(path).status_code == 403
    assert _api(people["director"]).get(path).status_code == 200


@pytest.mark.django_db
def test_approvals_counts_only_for_areas_the_user_may_open(people):
    keys = {e["key"] for e in _api(people["presenter"]).get("/api/v1/dashboard/approvals/").json()}
    assert keys == set()
    keys = {e["key"] for e in _api(people["director"]).get("/api/v1/dashboard/approvals/").json()}
    assert {"purchase_orders", "requisitions", "leave_requests"} <= keys
