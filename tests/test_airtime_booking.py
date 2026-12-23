"""
Scheduling a whole booking: frequency, period, days, times and duration
become individual airings, and every slot can report those details.
"""
from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role
from clients.tests.factories import ClientFactory
from core.models import AuditLog
from finance.services.payment_service import confirm_payment, record_payment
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
    """A client-portal login, tied to ``client``."""
    user = make_user()
    user.role, _ = Role.objects.get_or_create(name="client")
    user.client = client
    user.save()
    return user


@pytest.fixture
def world(db):
    people = {r: make_user(r) for r in ("reception", "finance", "programs_director", "presenter")}
    client, program = ClientFactory(), make_program()
    # The order below costs 300,000: 6 airings at 50,000.
    pay(make_invoice(client, amount="300000.00"), "300000.00", recorder=people["reception"], confirmer=people["finance"])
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
    assert "has no invoice yet" in str(r.data)
    assert "not paid for" in str(r.data)
    assert not AirtimeSlot.objects.exists() and not AirtimeBooking.objects.exists()
    order.refresh_from_db()
    assert order.status == EnrollmentStatus.READY_FOR_SCHEDULING


def _late_order(world, **invoice_fields):
    """Make the order a paid one whose dates (3 days, 2 times) have passed."""
    people, client, program, order, start = world
    today = timezone.localdate()
    invoice = make_invoice(client, amount="300000.00", days=(-7, -5))
    pay(invoice, "300000.00", recorder=people["reception"], confirmer=people["finance"])
    type(invoice).objects.filter(pk=invoice.pk).update(**invoice_fields)
    order.booking_start, order.booking_end = today - timedelta(days=7), today - timedelta(days=5)
    order.invoice = invoice
    order.save()
    # The client has no other invoice that could cover the new dates.
    client.invoices.exclude(pk=invoice.pk).update(status="cancelled")
    return invoice


def test_paid_order_can_move_to_new_dates(world):
    invoice = _late_order(world)
    api = _api(world[0]["programs_director"])
    r = api.post(BOOK, _payload(world), format="json")
    assert r.status_code == 201, r.data
    log = AuditLog.objects.get(action="airtime_booking.paid_order_moved")
    assert log.extra["invoice"] == invoice.reference_number

    # It can be cleared, but the order has no airings left to give.
    slot = AirtimeSlot.objects.first()
    assert api.post(f"{SLOTS}{slot.pk}/clear/", {}, format="json").status_code == 200
    later = str(world[4] + timedelta(days=5))
    r = api.post(BOOK, _payload(world, frequency="once", period_start=later, times=["10:00"]), format="json")
    assert r.status_code == 422 and "0 left" in str(r.data)


def test_moved_order_cannot_exceed_what_was_ordered_or_use_past_dates(world):
    _late_order(world)
    api = _api(world[0]["programs_director"])
    r = api.post(BOOK, _payload(world, period_end=str(world[4] + timedelta(days=3))), format="json")
    assert r.status_code == 422 and "paid for 6 airings" in str(r.data)
    yesterday = str(timezone.localdate() - timedelta(days=1))
    r = api.post(BOOK, _payload(world, frequency="once", period_start=yesterday), format="json")
    assert r.status_code == 400 and "in the past" in str(r.data)
    assert not AirtimeSlot.objects.exists()


def test_order_that_is_not_fully_paid_or_not_late_cannot_move(world):
    today = timezone.localdate()
    invoice = _late_order(world, amount="300001.00")
    api = _api(world[0]["programs_director"])
    assert "only partly paid" in str(api.post(BOOK, _payload(world), format="json").data)

    invoice.refresh_from_db()
    invoice.amount, invoice.period_end = "300000.00", today
    invoice.save()
    assert "only for airings from" in str(api.post(BOOK, _payload(world), format="json").data)

    # Without the order, its payment is no use for a different booking.
    invoice.period_end = today - timedelta(days=5)
    invoice.save()
    assert api.post(BOOK, _payload(world, enrollment=None), format="json").status_code == 422


def _refusal(world, **changes):
    """Book past every paid date, so the payment check always refuses."""
    start = world[4] + timedelta(days=200)
    r = _api(world[0]["programs_director"]).post(BOOK, _payload(
        world, period_start=str(start), period_end=str(start), **changes,
    ), format="json")
    assert r.status_code == 422, r.data
    return str(r.data)


def test_payment_refusal_says_what_is_wrong(world):
    people, client, program, order, start = world
    paid = client.invoices.get()
    invoice = make_invoice(client, amount="1000.00")
    order.invoice = invoice
    order.save()
    ref = invoice.reference_number

    assert f"{ref} has not been paid" in _refusal(world)
    payment = record_payment(
        invoice_id=invoice.pk, amount=Decimal("400.00"), method="cash",
        received_at=timezone.now(), actor=people["reception"],
    )
    assert "accounts have not confirmed" in _refusal(world)
    confirm_payment(payment_id=payment.pk, actor=people["finance"])
    assert f"{ref} is only partly paid" in _refusal(world)
    pay(invoice, "600.00", recorder=people["reception"], confirmer=people["finance"])
    assert f"{ref} is paid, but only for airings from" in _refusal(world)

    other = make_program()
    invoice.program = other
    invoice.save()
    assert f"but for the program {other.name}" in _refusal(world)

    # Without an order, the client's own invoices are named.
    invoice.delete()
    assert f"{paid.reference_number} is paid, but only" in _refusal(world, enrollment=None)


def test_queue_shows_each_orders_invoice(world):
    people, client, program, order, start = world
    api = _api(people["programs_director"])
    url = "/api/v1/products/enrollments/"
    assert api.get(url).data["results"][0]["invoice_status"] is None
    order.invoice = client.invoices.get()
    order.save()
    row = api.get(url).data["results"][0]
    assert row["invoice_status"] == "paid"
    assert row["invoice_reference"] == order.invoice.reference_number
    assert str(row["invoice_period_end"]) == str(order.invoice.period_end)


def test_presenter_clash_stops_the_whole_booking_and_names_the_time(world):
    api = _api(world[0]["programs_director"])
    assert api.post(BOOK, _payload(world, frequency="once", times=["17:00"]), format="json").status_code == 201
    r = api.post(BOOK, _payload(world, times=["17:00"]), format="json")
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


# --- only paid work is offered to the scheduler ------------------------------

PAID_AIRTIME = "/api/v1/finance/invoices/paid-airtime/"
ORDERS = "/api/v1/products/enrollments/"


def test_paid_airtime_lists_only_clients_who_can_be_scheduled(world):
    people, client, program, order, start = world
    unpaid, part = ClientFactory(), ClientFactory()
    make_invoice(unpaid)
    pay(make_invoice(part), "40000.00", recorder=people["reception"], confirmer=people["finance"])
    past = ClientFactory()
    pay(make_invoice(past, days=(-9, -2)), "100000.00", recorder=people["reception"], confirmer=people["finance"])

    rows = _api(people["programs_director"]).get(PAID_AIRTIME).data
    assert [r["id"] for r in rows] == [str(client.pk)]
    assert rows[0]["orders_waiting"] == 1
    assert rows[0]["paid"][0]["program"] is None
    assert "amount" not in str(rows)
    assert _api(people["presenter"]).get(PAID_AIRTIME).status_code == 403


def test_refunded_invoice_is_not_paid_airtime(world):
    from finance.models import Invoice, Payment, Refund, RefundStatus

    people, client, *_ = world
    assert Invoice.objects.fully_paid().count() == 1
    Refund.objects.create(
        payment=Payment.objects.get(), amount=Decimal("1.00"), reason="x",
        status=RefundStatus.PROCESSED, requested_by=people["finance"],
    )
    assert not Invoice.objects.fully_paid().exists()
    assert _api(people["programs_director"]).get(PAID_AIRTIME).data == []


def test_queue_separates_paid_orders(world):
    people, client, program, order, start = world
    api = _api(people["programs_director"])

    def ids(paid):
        rows = api.get(ORDERS, {"status": "ready_for_scheduling", "airtime_paid": paid}).data["results"]
        return [r["id"] for r in rows]

    # The client's general invoice pays for it.
    assert ids("true") == [str(order.pk)] and ids("false") == []
    # An invoice that is too small for the whole order does not.
    client.invoices.update(amount="299999.00")
    assert ids("true") == []
    client.invoices.update(amount="300000.00")
    # Once that invoice belongs to another order, it no longer does.
    general = client.invoices.get()
    other = Enrollment.objects.create(
        client=client, product=order.product, booking_start=start, booking_end=start,
        times=["09:00"], status=EnrollmentStatus.READY_FOR_SCHEDULING, invoice=general,
    )
    assert ids("true") == [str(other.pk)] and ids("false") == [str(order.pk)]
    todo = {t["key"]: t["count"] for t in api.get("/api/v1/reports/dashboard/").json()["todos"]}
    assert todo["enrollments_schedule"] == 1


def test_unpaid_order_cannot_be_released_for_scheduling(world):
    people, client, program, order, start = world
    api = _api(people["programs_director"])
    general = client.invoices.get()
    invoice = make_invoice(client)
    Enrollment.objects.filter(pk=order.pk).update(status=EnrollmentStatus.CONFIRMED, invoice=invoice)
    client.invoices.filter(pk=general.pk).update(status="cancelled")
    url = f"{ORDERS}{order.pk}/"
    calls = [
        lambda: api.patch(url, {"status": "ready_for_scheduling"}, format="json"),
        lambda: api.post(f"{url}ready_for_scheduling/", {}, format="json"),
    ]
    for call in calls:
        r = call()
        assert r.status_code == 409 and "not fully paid" in r.data["error"]

    pay(invoice, "100000.00", recorder=people["reception"], confirmer=people["finance"])
    for call in calls:
        assert call().status_code == 200
        Enrollment.objects.filter(pk=order.pk).update(status=EnrollmentStatus.CONFIRMED)
