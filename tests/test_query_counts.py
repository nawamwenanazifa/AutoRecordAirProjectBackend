"""
Pages must not get slower as the data grows.

Each endpoint below is called with a small data set and again with three
times as much. The number of database queries must stay the same: a list
or report that runs one extra query per row (the "N+1" problem) is fast
in testing and slow once the station has a few thousand records.
"""
import itertools

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APIClient

from tests.helpers import make_invoice, make_program, make_user, pay

_n = itertools.count(1)

ENDPOINTS = [
    "/api/v1/clients/",
    "/api/v1/finance/invoices/",
    "/api/v1/finance/payments/",
    "/api/v1/reports/receivables/",
    "/api/v1/reports/dashboard/",
    "/api/v1/reports/dashboard-stats/",
    "/api/v1/reports/dashboard-analytics/",
    "/api/v1/users/",
    "/api/v1/users/system-users/",
    "/api/v1/logs/audit/",
    "/api/v1/programs/",
    "/api/v1/departments/",
    "/api/v1/reports/financial/audit-reports/",
    "/api/v1/reports/analytics/",
    "/api/v1/reports/requisitions/",
    "/api/v1/requisitions/",
    "/api/v1/hr/attendance/",
]


def _seed(rows, *, recorder, confirmer):
    from clients.constants import ClientStatus, ClientType
    from clients.models import Client

    for _ in range(rows):
        i = next(_n)
        client = Client.objects.create(
            client_type=ClientType.COMPANY, company_name=f"Company {i}", contact_person="Someone",
            email=f"c{i}@example.test", phone_number=f"+2567000{i:05d}", status=ClientStatus.ACTIVE,
        )
        invoice = make_invoice(client, amount="100000.00")
        pay(invoice, "40000.00", recorder=recorder, confirmer=confirmer)
        presenter = make_user("presenter")
        make_program()
        _attendance(presenter)


def _attendance(user):
    from django.utils import timezone

    from hr.models import Attendance

    Attendance.objects.create(user=user, date=timezone.localdate(), status="present")


def _count(api, url):
    with CaptureQueriesContext(connection) as ctx:
        r = api.get(url)
    assert r.status_code == 200, (url, r.status_code, getattr(r, "data", None))
    return len(ctx.captured_queries)


@pytest.mark.django_db
def test_query_count_does_not_grow_with_rows():
    director = make_user("director")
    recorder = make_user("accountant")
    confirmer = make_user("finance")
    api = APIClient()
    api.force_authenticate(director)

    _seed(3, recorder=recorder, confirmer=confirmer)
    small = {url: _count(api, url) for url in ENDPOINTS}
    _seed(9, recorder=recorder, confirmer=confirmer)
    large = {url: _count(api, url) for url in ENDPOINTS}

    grew = {url: (small[url], large[url]) for url in ENDPOINTS if large[url] > small[url]}
    assert not grew, f"Queries grew with the data (small, large): {grew}"
