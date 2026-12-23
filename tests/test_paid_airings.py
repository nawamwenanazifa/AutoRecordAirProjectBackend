"""
Nothing airs without confirmed payment (spec §2.E, §7): a payment covers a
number of airings, an order's invoice covers the whole order, and money
paid back takes the airings it covered off air.
"""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from clients.tests.factories import ClientFactory
from core.models import AuditLog
from finance.models import Refund, RefundStatus
from notifications.models import Notification
from products.models import Enrollment, EnrollmentStatus, Product
from programs.constants import ClearanceStatus
from programs.exceptions import PaymentGateNotSatisfied
from programs.models import AirtimeSlot
from programs.services import create_airtime_slot
from tests.helpers import make_invoice, make_program, make_user, pay

SLOTS = "/api/v1/programs/airtime-slots/"
BOOK = f"{SLOTS}book/"
ISSUE = "/api/v1/finance/invoices/issue/"
PAID_AIRTIME = "/api/v1/finance/invoices/paid-airtime/"
ORDERS = "/api/v1/products/enrollments/"

pytestmark = pytest.mark.django_db


def _api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def _day(n):
    return timezone.localdate() + timedelta(days=n)


class World:
    """A program at 100,000 an airing, and a product on it at 50,000."""

    def __init__(self):
        roles = (
            "reception", "finance", "accountant", "programs_director", "presenter", "station_manager", "director",
        )
        self.people = {r: make_user(r) for r in roles}
        self.client, self.program = ClientFactory(), make_program()
        self.product = Product.objects.create(
            name="Morning spot", program=self.program, category="advert", default_price="50000",
        )
        self.pd = _api(self.people["programs_director"])

    def paid_invoice(self, amount, **kwargs):
        invoice = make_invoice(self.client, amount=amount, **kwargs)
        invoice.payment = pay(
            invoice, amount, recorder=self.people["reception"], confirmer=self.people["finance"],
        )
        return invoice

    def order(self, quantity=1, **kwargs):
        return Enrollment.objects.create(**{
            "client": self.client, "product": self.product, "quantity": quantity,
            "booking_start": _day(1), "booking_end": _day(quantity), "times": ["10:00"],
            "status": EnrollmentStatus.READY_FOR_SCHEDULING, **kwargs,
        })

    def book(self, days, first=1, at="10:00", order=None):
        return self.pd.post(BOOK, {
            "program": str(self.program.pk), "client": str(self.client.pk),
            "enrollment": str(order.pk) if order else None,
            "presenter": self.people["presenter"].pk, "frequency": "daily",
            "period_start": str(_day(first)), "period_end": str(_day(first + days - 1)),
            "times": [at], "duration_seconds": 45, "ad_copy": "Read this.",
        }, format="json")

    def refund(self, invoice, amount):
        """Take a refund through the real chain, to the money going out."""
        r = _api(self.people["finance"]).post("/api/v1/finance/refunds/", {
            "payment": str(invoice.payment.pk), "amount": amount, "reason": "Cancelled",
        }, format="json")
        assert r.status_code == 201, r.data
        url = f"/api/v1/finance/refunds/{r.data['id']}/"
        for role, step in (("station_manager", "approve"), ("director", "authorize"), ("accountant", "process")):
            r = _api(self.people[role]).post(f"{url}{step}/", {}, format="json")
            assert r.status_code == 200, (step, r.data)


@pytest.fixture
def w(db):
    return World()


# --- how many airings a payment covers ---------------------------------------

def test_invoice_without_an_order_pays_for_its_amount_at_the_program_price(w):
    w.paid_invoice("300000.00")
    r = w.book(4)
    assert r.status_code == 422 and "cover 3 more" in str(r.data)
    assert not AirtimeSlot.objects.exists()
    assert w.book(2).status_code == 201
    assert w.book(2, at="15:00").status_code == 422
    assert w.book(1, at="15:00").status_code == 201
    assert w.book(1, at="16:00").status_code == 422


def test_single_slot_is_limited_too(w):
    w.paid_invoice("100000.00")
    start = timezone.now() + timedelta(days=2)

    def create(hours):
        at = start + timedelta(hours=hours)
        return create_airtime_slot(
            program_id=w.program.pk, client_id=w.client.pk, scheduled_start=at,
            scheduled_end=at + timedelta(minutes=5), actor=w.people["programs_director"],
        )

    create(0)
    with pytest.raises(PaymentGateNotSatisfied):
        create(1)


def test_order_is_limited_to_its_quantity(w):
    order = w.order(quantity=3)
    order.invoice = w.paid_invoice("150000.00")
    order.save()
    r = w.book(4, order=order)
    assert r.status_code == 422 and "paid for 3 airings" in str(r.data)
    assert w.book(2, order=order).status_code == 201
    row = w.pd.get(f"{ORDERS}{order.pk}/").data
    assert (row["airings_paid"], row["airings_left"]) == (3, 1)
    assert w.book(2, first=3, order=order).status_code == 422
    assert w.book(1, first=3, order=order).status_code == 201


def test_order_with_a_short_invoice_gets_only_what_it_pays_for(w):
    order = w.order(quantity=5)
    order.invoice = w.paid_invoice("50000.00")
    order.save()
    r = w.book(2, order=order)
    assert r.status_code == 422 and "does not cover all 5" in str(r.data)
    assert w.book(1, order=order).status_code == 201

    # One that does not pay for a single airing is not paid airtime.
    tiny = w.order(status=EnrollmentStatus.CONFIRMED, invoice=w.paid_invoice("1000.00"))
    assert w.pd.post(f"{ORDERS}{tiny.pk}/ready_for_scheduling/").status_code == 409
    Enrollment.objects.filter(pk=tiny.pk).update(status=EnrollmentStatus.READY_FOR_SCHEDULING)
    assert w.book(1, first=9, order=tiny).status_code == 422


def test_an_orders_invoice_pays_for_that_order_only(w):
    paid = w.order(invoice=w.paid_invoice("50000.00"))
    unpaid = w.order(invoice=make_invoice(w.client, amount="50000.00"))
    r = w.book(1)
    assert r.status_code == 422 and "Scheduling Desk" in str(r.data)
    assert w.book(1, order=unpaid).status_code == 422
    assert w.pd.get(PAID_AIRTIME).data == []
    assert w.book(1, order=paid).status_code == 201


def test_one_general_invoice_cannot_pay_twice(w):
    w.paid_invoice("150000.00")
    order = w.order(quantity=3)
    assert w.book(1).status_code == 201
    assert w.book(2, first=3, order=order).status_code == 422
    assert w.book(1, first=3, order=order).status_code == 201


def test_price_rise_does_not_shrink_a_paid_order(w):
    order = w.order(quantity=2)
    order.invoice, order.airings_invoiced = w.paid_invoice("100000.00"), 2
    order.save()
    Product.objects.update(default_price="90000")
    assert w.book(2, order=order).status_code == 201


def test_an_airing_taken_off_air_gives_its_place_back_once(w):
    w.paid_invoice("100000.00")
    assert w.book(1).status_code == 201
    old = AirtimeSlot.objects.get()
    assert w.pd.post(f"{SLOTS}{old.pk}/block/", {"reason": "Clash"}, format="json").status_code == 200
    assert w.book(1, first=2).status_code == 201
    r = w.pd.post(f"{SLOTS}{old.pk}/clear/", {}, format="json")
    assert r.status_code == 422, r.data


def test_moving_an_airing_does_not_need_a_second_payment(w):
    w.paid_invoice("100000.00")
    assert w.book(1).status_code == 201
    slot = AirtimeSlot.objects.get()
    r = w.pd.post(f"{SLOTS}{slot.pk}/change/", {
        "scheduled_start": (slot.scheduled_start + timedelta(days=2)).isoformat(),
    }, format="json")
    assert r.status_code == 200, r.data


def test_paid_airtime_says_what_is_left_and_drops_what_is_used_up(w):
    w.paid_invoice("200000.00", program=w.program)
    assert w.pd.get(PAID_AIRTIME).data[0]["paid"][0]["airings_left"] == 2
    w.book(1)
    assert w.pd.get(PAID_AIRTIME).data[0]["paid"][0]["airings_left"] == 1
    w.book(1, first=2)
    assert w.pd.get(PAID_AIRTIME).data == []


# --- the invoice covers the order --------------------------------------------

def test_invoice_must_cover_the_whole_order(w):
    order = w.order(quantity=5, status=EnrollmentStatus.RECEIVED)
    api = _api(w.people["accountant"])

    def issue(**changes):
        return api.post(ISSUE, {
            "client": str(w.client.pk), "category": "advertisement", "amount": "250000",
            "period_start": _day(1), "period_end": _day(5), "enrollment": str(order.pk), **changes,
        }, format="json")

    r = issue(amount="50000")
    assert r.status_code == 400 and "250,000" in str(r.data)
    assert issue(currency="USD").status_code == 400
    assert issue(client=str(ClientFactory().pk)).status_code == 400
    order.refresh_from_db()
    assert order.invoice is None

    assert issue().status_code == 201
    order.refresh_from_db()
    assert order.airings_invoiced == 5


# --- refunds -----------------------------------------------------------------

def _statuses(**filters):
    return list(
        AirtimeSlot.objects.filter(**filters).order_by("scheduled_start").values_list("clearance_status", flat=True)
    )


def _clear_all(w):
    for pk in AirtimeSlot.objects.values_list("pk", flat=True):
        assert w.pd.post(f"{SLOTS}{pk}/clear/", {}, format="json").status_code == 200


def test_refund_takes_only_the_refunded_orders_airings_off_air(w):
    refunded = w.order(quantity=2, invoice=w.paid_invoice("100000.00"))
    kept = w.order(quantity=1, invoice=w.paid_invoice("50000.00"))
    assert w.book(2, order=refunded).status_code == 201
    assert w.book(1, at="15:00", order=kept).status_code == 201
    _clear_all(w)
    aired = AirtimeSlot.objects.filter(enrollment=refunded).order_by("scheduled_start").first()
    AirtimeSlot.objects.filter(pk=aired.pk).update(completion_logged_at=timezone.now())
    Notification.objects.all().delete()

    w.refund(refunded.invoice, "100000.00")

    assert _statuses(enrollment=refunded) == [ClearanceStatus.CLEARED, ClearanceStatus.BLOCKED]
    assert _statuses(enrollment=kept) == [ClearanceStatus.CLEARED]
    slot = AirtimeSlot.objects.get(clearance_status=ClearanceStatus.BLOCKED)
    assert refunded.invoice.reference_number in slot.block_reason
    assert AuditLog.objects.filter(action="airtime_slot.blocked").count() == 1
    note = Notification.objects.get(recipient=w.people["presenter"])
    assert "Do not air" in note.message
    assert w.pd.post(f"{SLOTS}{slot.pk}/clear/", {}, format="json").status_code == 422


def test_refund_of_one_of_two_invoices_leaves_what_the_other_pays_for(w):
    w.paid_invoice("100000.00")
    other = w.paid_invoice("100000.00")
    assert w.book(2).status_code == 201
    w.refund(other, "100000.00")
    assert _statuses() == [ClearanceStatus.PENDING, ClearanceStatus.BLOCKED]


def test_nothing_comes_off_air_before_the_refund_is_paid_out(w):
    invoice = w.paid_invoice("100000.00")
    assert w.book(1).status_code == 201
    Refund.objects.create(
        payment=invoice.payment, amount=Decimal("100000"), reason="x", status=RefundStatus.AUTHORIZED,
        requested_by=w.people["finance"],
    )
    assert _statuses() == [ClearanceStatus.PENDING]


# --- what the presenter is told ----------------------------------------------

def test_presenter_is_told_once_when_airings_are_booked_and_when_they_are_cleared(w):
    w.paid_invoice("500000.00")
    presenter = w.people["presenter"]
    assert w.book(5).status_code == 201
    booked = Notification.objects.get(recipient=presenter)
    assert booked.title.startswith("New airings for you") and "and 2 more" in booked.message
    slot = AirtimeSlot.objects.order_by("scheduled_start").first()
    r = w.pd.post(f"{SLOTS}{slot.pk}/clear/", {"whole_booking": True}, format="json")
    assert r.status_code == 200, r.data
    cleared = Notification.objects.filter(recipient=presenter).exclude(pk=booked.pk).get()
    assert cleared.title.startswith("Cleared to air") and w.program.name in cleared.message
