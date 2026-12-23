"""The station's own programs go on the schedule without a client or a payment."""
from datetime import timedelta

import pytest
from django.utils import timezone

from clients.models import Client
from clients.tests.factories import ClientFactory
from tests.helpers import make_program, make_user
from tests.test_requisition_chain import _api

SLOTS = "/api/v1/programs/airtime-slots/"
pytestmark = pytest.mark.django_db


@pytest.fixture
def booking():
    today = timezone.localdate()
    return {
        "program": str(make_program().pk), "frequency": "daily", "times": ["06:00"], "duration_seconds": 3600,
        "period_start": str(today + timedelta(days=1)), "period_end": str(today + timedelta(days=3)),
    }


def test_station_program_airs_without_payment_once_cleared(booking):
    pd = _api(make_user("programs_director"))
    r = pd.post(f"{SLOTS}book/", {**booking, "station_program": True}, format="json")
    assert r.status_code == 201 and r.data["total_airings"] == 3, r.data
    slot = pd.get(SLOTS).data["results"][0]
    assert slot["station_program"] is True and slot["client_display"] == "The station"
    assert slot["clearance_status"] == "pending"
    assert pd.post(f"{SLOTS}{slot['id']}/complete/").status_code != 200
    assert pd.post(f"{SLOTS}{slot['id']}/clear/", {"whole_booking": True}, format="json").status_code == 200
    r = pd.post(f"{SLOTS}{slot['id']}/complete/", {}, format="json")
    assert r.status_code == 200, r.data


def test_a_client_airing_cannot_pass_as_the_stations_own(booking):
    pd, client = _api(make_user("programs_director")), ClientFactory()
    # Nobody chosen by mistake, or a client named: no free airtime.
    assert pd.post(f"{SLOTS}book/", booking, format="json").status_code == 400
    r = pd.post(f"{SLOTS}book/", {**booking, "client": str(client.pk), "station_program": True}, format="json")
    assert r.status_code == 400
    assert pd.post(f"{SLOTS}book/", {**booking, "client": str(client.pk)}, format="json").status_code in (402, 422)


def test_the_station_is_not_a_client(booking):
    station = Client.objects.station()
    assert Client.objects.station() == station
    pd = _api(make_user("programs_director"))
    assert pd.post(f"{SLOTS}book/", {**booking, "client": str(station.pk)}, format="json").status_code == 404
    admin = _api(make_user("admin"))
    assert admin.get("/api/v1/clients/").data["count"] == 0
    r = _api(make_user("finance")).post("/api/v1/finance/invoices/issue/", {
        "client": str(station.pk), "category": "advert", "amount": "1000",
        "due_date": str(timezone.localdate()),
    }, format="json")
    assert r.status_code in (400, 404)
