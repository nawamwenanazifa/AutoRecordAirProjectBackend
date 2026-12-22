"""
Scheduling a whole booking: frequency, period, days, times and duration
become individual airings, and every slot can report those details.
"""
from datetime import date, time, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role
from clients.tests.factories import ClientFactory
from core.models import AuditLog
from products.models import Enrollment, EnrollmentStatus, Product
from programs.models import AirtimeBooking, AirtimeSlot
from programs.services.airtime_booking_service import airing_dates
from tests.helpers import make_invoice, make_program, make_user, pay

SLOTS = "/api/v1/programs/airtime-slots/"
BOOK = f"{SLOTS}book/"


def _api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def _portal_user(client):
    """A client-portal login. User has no saved link to a client yet, so the
    link is set on the instance, which is what the view reads."""
    user = make_user()
    user.role, _ = Role.objects.get_or_create(name="client")
    user.client = client
    user.save()
    return user


@pytest.fixture
def world(db):
    people = {r: make_user(r) for r in ("reception", "finance", "programs_director", "presenter")}
    client, program = ClientFactory(), make_program()
    pay(make_invoice(client), "100000.00", recorder=people["reception"], confirmer=people["finance"])
    product = Product.objects.create(
        name="Morning spot", program=program, category="advert", default_price="50000",
    )
    start = timezone.localdate() + timedelta(days=1)
    order = Enrollment.objects.create(
        client=client, product=product, quantity=6, booking_start=start,
        booking_end=start + timedelta(days=2), times=["10:00", "17:00"],
        status=EnrollmentStatus.READY_FOR_SCHEDULING,
    )
    return people, client, program, order, start


def _payload(world, **changes):
    people, client, program, order, start = world
    return {
        "program": str(program.pk), "client": str(client.pk), "enrollment": str(order.pk),
        "presenter": people["presenter"].pk, "frequency": "daily",
        "period_start": str(start), "period_end": str(start + timedelta(days=2)),
        "times": ["10:00", "17:00"], "duration_seconds": 45,
        "ad_copy": "Read this.", "instructions": "Play the jingle first.", **changes,
    }


# --- dates -------------------------------------------------------------------

def test_airing_dates_for_each_frequency():
    start, end = date(2027, 1, 31), date(2027, 4, 30)  # start is a Sunday
    assert airing_dates(frequency="once", period_start=start, period_end=end) == [start]
    assert len(airing_dates(frequency="daily", period_start=start, period_end=end)) == 90
    assert airing_dates(frequency="monthly", period_start=start, period_end=end) == [
        date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31), date(2027, 4, 30),
    ]
    two_weeks = date(2027, 2, 13)
    assert airing_dates(frequency="weekly", period_start=start, period_end=two_weeks) == [
        date(2027, 1, 31), date(2027, 2, 7),
    ]
    assert airing_dates(frequency="weekly", period_start=start, period_end=two_weeks, weekdays=[0, 4]) == [
        date(2027, 2, 1), date(2027, 2, 5), date(2027, 2, 8), date(2027, 2, 12),
    ]


# --- booking -----------------------------------------------------------------

def test_booking_an_order_creates_every_airing_with_its_details(world):
    people, client, program, order, start = world
    api = _api(people["programs_director"])
    r = api.post(BOOK, _payload(world), format="json")
    assert r.status_code == 201, r.data
    assert r.data["total_airings"] == 6

    slots = list(AirtimeSlot.objects.order_by("scheduled_start"))
    first = timezone.localtime(slots[0].scheduled_start)
    assert (first.date(), first.time()) == (start, time(10, 0))
    assert [s.airing_number for s in slots] == [1, 2, 3, 4, 5, 6]
    assert {s.duration_seconds for s in slots} == {45}
    order.refresh_from_db()
    assert order.status == EnrollmentStatus.SCHEDULED
    assert AuditLog.objects.filter(action="airtime_booking.created").count() == 1

    row = api.get(SLOTS).data["results"][0]
    assert row["frequency"] == "daily"
    assert row["frequency_display"] == "Daily"
    assert row["duration_seconds"] == 45
    assert row["times"] == ["10:00", "17:00"]
    assert (row["airing_number"], row["total_airings"]) == (1, 6)
    assert (row["product_name"], row["product_category"], row["order_quantity"]) == (
        "Morning spot", "Advertisement", 6,
    )
    detail = api.get(f"{SLOTS}{row['id']}/").data
    assert detail["instructions"] == "Play the jingle first."
    assert str(detail["period_end"]) == str(start + timedelta(days=2))
    assert detail["program_category"] == "Adverts"


def test_client_portal_does_not_see_studio_instructions(world):
    people, client, *_ = world
    _api(people["programs_director"]).post(BOOK, _payload(world), format="json")
    portal = _portal_user(client)
    api = _api(portal)
    row = api.get(SLOTS).data["results"][0]
    assert row["frequency_display"] == "Daily"
    detail = api.get(f"{SLOTS}{row['id']}/").data
    assert detail["instructions"] == ""


def test_unpaid_date_stops_the_whole_booking(world):
    people, client, program, order, start = world
    r = _api(people["programs_director"]).post(
        BOOK, _payload(world, period_end=str(start + timedelta(days=60))), format="json",
    )
    assert r.status_code == 422, r.data
    assert "No fully paid invoice" in str(r.data)
    assert not AirtimeSlot.objects.exists() and not AirtimeBooking.objects.exists()
    order.refresh_from_db()
    assert order.status == EnrollmentStatus.READY_FOR_SCHEDULING


def test_presenter_clash_stops_the_whole_booking_and_names_the_time(world):
    api = _api(world[0]["programs_director"])
    assert api.post(BOOK, _payload(world, frequency="once", times=["17:00"]), format="json").status_code == 201
    r = api.post(BOOK, _payload(world), format="json")
    assert r.status_code == 409, r.data
    assert "17:00" in str(r.data)
    assert AirtimeSlot.objects.count() == 1


@pytest.mark.parametrize("changes", [
    {"times": []},
    {"duration_seconds": 0},
    {"times": ["10:00", "10:30"], "duration_seconds": 3600},
    {"period_end": "2020-01-01"},
    {"period_end": None},
    {"frequency": "weekly", "weekdays": [7]},
])
def test_bad_bookings_are_refused(world, changes):
    r = _api(world[0]["programs_director"]).post(BOOK, _payload(world, **changes), format="json")
    assert r.status_code == 400, r.data
    assert not AirtimeSlot.objects.exists()


def test_only_schedulers_can_book(world):
    for role in ("presenter", "reception", "finance"):
        assert _api(world[0][role]).post(BOOK, _payload(world), format="json").status_code == 403


# --- clearing, filtering, speed ----------------------------------------------

def test_clear_whole_booking(world):
    api = _api(world[0]["programs_director"])
    api.post(BOOK, _payload(world), format="json")
    slot = AirtimeSlot.objects.first()
    assert api.post(f"{SLOTS}{slot.pk}/clear/", {}, format="json").status_code == 200
    assert AirtimeSlot.objects.cleared().count() == 1
    r = api.post(f"{SLOTS}{slot.pk}/clear/", {"whole_booking": True}, format="json")
    assert r.status_code == 200, r.data
    assert AirtimeSlot.objects.cleared().count() == 6


def test_filters(world):
    people, client, *_ = world
    api = _api(people["programs_director"])
    api.post(BOOK, _payload(world), format="json")
    slot = AirtimeSlot.objects.first()
    slot.completion_logged_at = timezone.now()
    slot.save()

    def count(**params):
        return api.get(SLOTS, params).data["count"]

    assert count(completed="true") == 1
    assert count(completed="false") == 5
    assert count(search="morning") == 6
    assert count(search="nothing like this") == 0
    assert count(booking=str(slot.booking_id)) == 6


def test_slot_list_queries_do_not_grow(world):
    people = world[0]
    api = _api(people["programs_director"])

    def queries(who):
        with CaptureQueriesContext(connection) as ctx:
            assert _api(who).get(SLOTS).status_code == 200
        return len(ctx.captured_queries)

    portal = _portal_user(world[1])
    viewers = [people["programs_director"], people["presenter"], portal]
    api.post(BOOK, _payload(world, frequency="once", times=["08:00"]), format="json")
    before = [queries(v) for v in viewers]
    api.post(BOOK, _payload(world), format="json")
    assert [queries(v) for v in viewers] == before
