"""
Scheduling queue fields and the customer show log.

* The scheduling queue needs the client and the product of each order.
* Scheduling an order links the airing to it and moves it to Scheduled.
* Every aired show can be confirmed (or disputed) by the customer, and
  the show log lists them per client.
"""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from clients.tests.factories import ClientFactory
from products.models import Enrollment, EnrollmentStatus, Product
from programs.exceptions import (
    AirtimeSlotNotAired,
    CustomerConfirmationLocked,
    EnrollmentNotSchedulable,
)
from programs.services import (
    clear_airtime_slot,
    create_airtime_slot,
    log_airtime_completion,
    record_customer_confirmation,
)
from tests.helpers import make_invoice, make_program, make_user, pay, slot_window

SHOW_LOGS = "/api/v1/programs/show-logs/"


def _api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def setup(db):
    people = {
        "desk": make_user("reception"),
        "finance": make_user("finance"),
        "pd": make_user("programs_director"),
        "presenter": make_user("presenter"),
    }
    client, program = ClientFactory(), make_program()
    pay(make_invoice(client, amount="150000.00"), "150000.00", recorder=people["desk"], confirmer=people["finance"])
    product = Product.objects.create(
        name="Morning spot", program=program, category="advert", default_price=Decimal("50000"),
    )
    today = timezone.localdate()
    enrollment = Enrollment.objects.create(
        client=client, product=product, booking_start=today, booking_end=today + timedelta(days=7),
        times=["10:00"], status=EnrollmentStatus.READY_FOR_SCHEDULING,
    )
    return people, client, program, product, enrollment


def _aired_slot(people, client, program, enrollment=None, days_ahead=3):
    start, end = slot_window(days_ahead)
    slot = create_airtime_slot(
        program_id=program.pk, client_id=client.pk, scheduled_start=start, scheduled_end=end,
        enrollment_id=enrollment.pk if enrollment else None, actor=people["pd"],
    )
    clear_airtime_slot(slot_id=slot.pk, actor=people["pd"])
    return log_airtime_completion(slot_id=slot.pk, actor=people["pd"])


@pytest.mark.django_db
def test_enrollment_list_carries_client_and_product_for_the_queue(setup):
    people, client, program, product, enrollment = setup
    r = _api(people["pd"]).get("/api/v1/products/enrollments/", {"status": "ready_for_scheduling"})
    assert r.status_code == 200
    rows = r.data["results"] if isinstance(r.data, dict) else r.data
    row = next(x for x in rows if str(x["id"]) == str(enrollment.pk))
    assert row["client_display"] == client.display_name
    assert row["client_code"] == client.client_code
    assert row["product_name"] == "Morning spot"
    assert row["product_category"] == "Advertisement"
    assert str(row["product_program"]) == str(program.pk)
    assert row["product_program_name"] == program.name


@pytest.mark.django_db
def test_scheduling_an_order_links_it_and_marks_it_scheduled(setup):
    people, client, program, product, enrollment = setup
    start, end = slot_window()
    r = _api(people["pd"]).post("/api/v1/programs/airtime-slots/schedule/", {
        "program": str(program.pk), "client": str(client.pk), "enrollment": str(enrollment.pk),
        "scheduled_start": start.isoformat(), "scheduled_end": end.isoformat(),
    }, format="json")
    assert r.status_code == 201, r.data
    enrollment.refresh_from_db()
    assert enrollment.status == EnrollmentStatus.SCHEDULED
    assert enrollment.airtime_slots.count() == 1


@pytest.mark.django_db
def test_order_of_another_client_cannot_be_scheduled(setup):
    people, client, program, product, enrollment = setup
    other = ClientFactory()
    pay(make_invoice(other), "100000.00", recorder=people["desk"], confirmer=people["finance"])
    start, end = slot_window()
    with pytest.raises(EnrollmentNotSchedulable):
        create_airtime_slot(program_id=program.pk, client_id=other.pk, scheduled_start=start,
                            scheduled_end=end, enrollment_id=enrollment.pk, actor=people["pd"])


@pytest.mark.django_db
def test_unconfirmed_order_cannot_be_scheduled(setup):
    people, client, program, product, enrollment = setup
    enrollment.status = EnrollmentStatus.RECEIVED
    enrollment.save()
    start, end = slot_window()
    with pytest.raises(EnrollmentNotSchedulable):
        create_airtime_slot(program_id=program.pk, client_id=client.pk, scheduled_start=start,
                            scheduled_end=end, enrollment_id=enrollment.pk, actor=people["pd"])


@pytest.mark.django_db
def test_customer_cannot_confirm_a_show_that_has_not_aired(setup):
    people, client, program, product, enrollment = setup
    start, end = slot_window()
    slot = create_airtime_slot(program_id=program.pk, client_id=client.pk, scheduled_start=start,
                               scheduled_end=end, actor=people["pd"])
    with pytest.raises(AirtimeSlotNotAired):
        record_customer_confirmation(slot_id=slot.pk, actor=people["desk"], status="confirmed", channel="phone")


@pytest.mark.django_db
def test_dispute_then_confirm_then_locked(setup):
    people, client, program, product, enrollment = setup
    slot = _aired_slot(people, client, program, enrollment)
    api = _api(people["desk"])

    r = api.post(f"{SHOW_LOGS}{slot.pk}/confirm/", {"status": "disputed", "channel": "phone"}, format="json")
    assert r.status_code == 400  # a dispute needs a note

    r = api.post(f"{SHOW_LOGS}{slot.pk}/confirm/",
                 {"status": "disputed", "channel": "phone", "note": "Did not hear it"}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["state"] == "disputed"

    r = api.post(f"{SHOW_LOGS}{slot.pk}/confirm/",
                 {"status": "confirmed", "channel": "in_person", "contact_name": "Jane"}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["state"] == "confirmed"
    assert r.data["customer_contact_name"] == "Jane"
    assert r.data["product_name"] == "Morning spot"

    with pytest.raises(CustomerConfirmationLocked):
        record_customer_confirmation(slot_id=slot.pk, actor=people["desk"], status="disputed",
                                     channel="phone", note="changed mind")


@pytest.mark.django_db
def test_show_log_lists_per_client_with_state_filter_and_summary(setup):
    people, client, program, product, enrollment = setup
    aired = _aired_slot(people, client, program, enrollment, days_ahead=3)
    start, end = slot_window(5)
    create_airtime_slot(program_id=program.pk, client_id=client.pk, scheduled_start=start,
                        scheduled_end=end, actor=people["pd"])
    record_customer_confirmation(slot_id=aired.pk, actor=people["desk"], status="confirmed", channel="sms")

    other = ClientFactory()
    pay(make_invoice(other), "100000.00", recorder=people["desk"], confirmer=people["finance"])
    _aired_slot(people, other, program, days_ahead=7)

    api = _api(people["desk"])
    r = api.get(SHOW_LOGS, {"client": str(client.pk)})
    rows = r.data["results"] if isinstance(r.data, dict) else r.data
    assert r.status_code == 200 and len(rows) == 2
    assert {row["state"] for row in rows} == {"confirmed", "scheduled"}

    r = api.get(SHOW_LOGS, {"client": str(client.pk), "state": "confirmed"})
    rows = r.data["results"] if isinstance(r.data, dict) else r.data
    assert [row["id"] for row in rows] == [str(aired.pk)]

    r = api.get(f"{SHOW_LOGS}summary/", {"client": str(client.pk)})
    assert r.data == {"total": 2, "scheduled": 1, "aired": 0, "confirmed": 1, "disputed": 0}

    r = api.get(f"{SHOW_LOGS}summary/")
    assert r.data["total"] == 3 and r.data["aired"] == 1


@pytest.mark.django_db
def test_show_log_access_follows_the_permission_registry(setup):
    people, client, program, product, enrollment = setup
    slot = _aired_slot(people, client, program, enrollment)
    presenter = _api(people["presenter"])
    assert presenter.get(SHOW_LOGS).status_code == 403
    r = presenter.post(f"{SHOW_LOGS}{slot.pk}/confirm/", {"status": "confirmed", "channel": "phone"}, format="json")
    assert r.status_code == 403
    assert APIClient().get(SHOW_LOGS).status_code == 401
