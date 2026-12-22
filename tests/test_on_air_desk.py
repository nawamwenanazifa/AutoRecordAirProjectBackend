"""
The programs director's on-air desk: the day's running order, taking an
airing off air, and moving it, re-assigning it or correcting its script.
"""
from datetime import datetime, time, timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Role
from clients.tests.factories import ClientFactory
from core.models import AuditLog
from notifications.models import Notification
from programs.constants import ClearanceStatus
from programs.models import AirtimeSlot
from reports.selectors.dashboard_selectors import dashboard_overview
from tests.helpers import make_invoice, make_program, make_user, pay

SLOTS = "/api/v1/programs/airtime-slots/"


def _api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def world(db):
    people = {r: make_user(r) for r in ("reception", "finance", "programs_director", "presenter", "production_manager")}
    client, program = ClientFactory(), make_program()
    pay(make_invoice(client), "100000.00", recorder=people["reception"], confirmer=people["finance"])
    return {**people, "client": client, "program": program, "pd": _api(people["programs_director"])}


def _slot(world, start, minutes=30, **extra):
    return AirtimeSlot.objects.create(**{
        "program": world["program"], "client": world["client"], "presenter": world["presenter"],
        "scheduled_start": start, "scheduled_end": start + timedelta(minutes=minutes),
        "clearance_status": ClearanceStatus.CLEARED, **extra,
    })


def _tomorrow(hour=10):
    day = timezone.localdate() + timedelta(days=1)
    return timezone.make_aware(datetime.combine(day, time(hour)))


def _titles(user):
    return list(Notification.objects.filter(recipient=user).values_list("title", flat=True))


# --- Running order -----------------------------------------------------------

def test_running_order_says_where_every_slot_stands(world):
    now = timezone.now()
    past, later = now - timedelta(hours=2), now + timedelta(hours=2)
    expected = {
        _slot(world, past, completion_logged_at=now).pk: "aired",
        _slot(world, past).pk: "not_logged",
        _slot(world, past, clearance_status="blocked").pk: "blocked",
        _slot(world, now - timedelta(minutes=5)).pk: "on_air",
        _slot(world, later).pk: "upcoming",
        _slot(world, later, clearance_status="pending").pk: "uncleared",
    }
    found = {}
    # The slots can fall on either side of midnight, depending on when this runs.
    for day in {timezone.localdate(now + timedelta(hours=h)) for h in (-2, 0, 2)}:
        data = world["pd"].get(f"{SLOTS}on-air/", {"date": day.isoformat()}).data
        found |= {row["id"]: row["state"] for row in data["slots"]}
        assert sum(data["counts"].values()) == len(data["slots"])
    assert found == {str(pk): state for pk, state in expected.items()}


def test_running_order_is_one_day_in_order_including_a_show_past_midnight(world):
    noon, morning, late = _slot(world, _tomorrow(12)), _slot(world, _tomorrow(8)), _slot(world, _tomorrow(23), minutes=120)
    day = timezone.localdate() + timedelta(days=1)

    def ids(d):
        return [r["id"] for r in world["pd"].get(f"{SLOTS}on-air/", {"date": d.isoformat()}).data["slots"]]

    assert ids(day) == [str(s.pk) for s in (morning, noon, late)]
    assert ids(day + timedelta(days=1)) == [str(late.pk)]
    assert world["pd"].get(f"{SLOTS}on-air/", {"date": "tomorrow"}).status_code == 400


def test_running_order_queries_do_not_grow_with_the_day(world):
    day = (timezone.localdate() + timedelta(days=1)).isoformat()

    def count():
        with CaptureQueriesContext(connection) as ctx:
            assert world["pd"].get(f"{SLOTS}on-air/", {"date": day}).status_code == 200
        return len(ctx)

    _slot(world, _tomorrow(8))
    count()
    one = count()
    for hour in range(9, 15):
        _slot(world, _tomorrow(hour))
    assert count() == one


@pytest.mark.parametrize("role", ["presenter", "production_manager", "reception"])
def test_only_the_on_air_desk_may_use_it(world, role):
    slot, api = _slot(world, _tomorrow()), _api(world[role])
    assert api.get(f"{SLOTS}on-air/").status_code == 403
    for action, body in (("block", {"reason": "x"}), ("change", {"ad_copy": "x"})):
        assert api.post(f"{SLOTS}{slot.pk}/{action}/", body, format="json").status_code in (403, 404)
    slot.refresh_from_db()
    assert (slot.clearance_status, slot.ad_copy) == ("cleared", "")


# --- Taking a slot off air ---------------------------------------------------

def test_block_then_clear_again(world):
    slot = _slot(world, _tomorrow())
    assert world["pd"].post(f"{SLOTS}{slot.pk}/block/", {}, format="json").status_code == 400

    res = world["pd"].post(f"{SLOTS}{slot.pk}/block/", {"reason": "Wrong advert"}, format="json")
    assert res.status_code == 200, res.data
    assert (res.data["clearance_status"], res.data["block_reason"]) == ("blocked", "Wrong advert")
    assert _titles(world["presenter"]) == [f"Off air: {world['program'].name}"]
    assert AuditLog.objects.filter(action="airtime_slot.blocked", entity_id=str(slot.pk)).exists()

    assert world["pd"].post(f"{SLOTS}{slot.pk}/block/", {"reason": "Again"}, format="json").status_code == 409
    presenter = _api(world["presenter"])
    assert presenter.post(f"{SLOTS}{slot.pk}/complete/", {}, format="json").status_code == 422

    res = world["pd"].post(f"{SLOTS}{slot.pk}/clear/", {}, format="json")
    assert (res.data["clearance_status"], res.data["block_reason"]) == ("cleared", "")


def test_an_aired_slot_cannot_be_blocked_or_changed(world):
    slot = _slot(world, timezone.now() - timedelta(hours=1), completion_logged_at=timezone.now())
    assert world["pd"].post(f"{SLOTS}{slot.pk}/block/", {"reason": "x"}, format="json").status_code == 422
    assert world["pd"].post(f"{SLOTS}{slot.pk}/change/", {"ad_copy": "x"}, format="json").status_code == 422


def test_the_client_portal_does_not_see_why_a_slot_is_off_air(world):
    slot = _slot(world, _tomorrow(), clearance_status="blocked", block_reason="Late payer")
    user = make_user()
    user.role, _ = Role.objects.get_or_create(name="client")
    user.client = world["client"]
    api = _api(user)
    assert api.get(f"{SLOTS}{slot.pk}/").data["block_reason"] == ""
    assert api.get(SLOTS).data["results"][0]["block_reason"] == ""


def test_a_blocked_slot_does_not_count_as_missed(world):
    start = timezone.now() - timedelta(minutes=40)
    _slot(world, start)
    _slot(world, start, clearance_status="blocked")
    data = dashboard_overview(world["programs_director"], 7)
    assert data["programs"]["slots_missed"] == 1
    mine = {t["key"]: t["count"] for t in dashboard_overview(world["presenter"], 7)["todos"]}
    assert mine["my_slots_log"] == 1


def test_a_show_logged_before_it_ends_does_not_push_the_rate_over_100(world):
    now = timezone.now()
    _slot(world, now - timedelta(minutes=40), completion_logged_at=now)
    _slot(world, now - timedelta(minutes=5), completion_logged_at=now)
    assert dashboard_overview(world["programs_director"], 7)["programs"]["on_air_rate"] == 100


# --- Changing a slot ---------------------------------------------------------

def test_a_missed_airing_is_given_a_new_time_and_keeps_its_length(world):
    slot = _slot(world, timezone.now() - timedelta(hours=3), minutes=45)
    res = world["pd"].post(f"{SLOTS}{slot.pk}/change/", {"scheduled_start": _tomorrow(9).isoformat()}, format="json")
    assert res.status_code == 200, res.data
    slot.refresh_from_db()
    assert slot.scheduled_start == _tomorrow(9)
    assert slot.scheduled_end == _tomorrow(9) + timedelta(minutes=45)
    assert slot.clearance_status == "cleared"
    assert _titles(world["presenter"]) == ["Airing moved"]


def test_a_new_time_must_be_ahead_paid_for_and_free(world):
    slot, other = _slot(world, _tomorrow(10)), _slot(world, _tomorrow(14))
    url = f"{SLOTS}{slot.pk}/change/"

    def move(start):
        return world["pd"].post(url, {"scheduled_start": start.isoformat()}, format="json")

    assert move(timezone.now() - timedelta(hours=1)).status_code == 400
    # The invoice covers 30 days.
    assert move(_tomorrow() + timedelta(days=60)).data["error"]["code"] == "PAYMENT_NOT_CONFIRMED"
    assert move(other.scheduled_start + timedelta(minutes=10)).data["error"]["code"] == "AIRTIME_OVERLAP"
    slot.refresh_from_db()
    assert slot.scheduled_start == _tomorrow(10)
    assert _titles(world["presenter"]) == []


def test_changing_presenter_tells_both_and_checks_the_new_one_is_free(world):
    slot, stand_in = _slot(world, _tomorrow()), make_user("presenter")
    url = f"{SLOTS}{slot.pk}/change/"
    busy = _slot(world, _tomorrow(), presenter=stand_in)
    assert world["pd"].post(url, {"presenter": stand_in.pk}, format="json").data["error"]["code"] == "AIRTIME_OVERLAP"
    busy.delete()

    res = world["pd"].post(url, {"presenter": stand_in.pk, "ad_copy": "New words"}, format="json")
    assert res.status_code == 200, res.data
    assert (res.data["presenter"], res.data["ad_copy"]) == (stand_in.pk, "New words")
    assert _titles(world["presenter"]) == ["An airing was given to someone else"]
    assert _titles(stand_in) == ["New airing for you"]


def test_saving_without_a_change_does_nothing(world):
    slot = _slot(world, _tomorrow())
    res = world["pd"].post(f"{SLOTS}{slot.pk}/change/", {
        "scheduled_start": slot.scheduled_start.isoformat(), "scheduled_end": slot.scheduled_end.isoformat(),
        "presenter": world["presenter"].pk, "ad_copy": "",
    }, format="json")
    assert res.status_code == 200
    assert not Notification.objects.exists()
    assert not AuditLog.objects.filter(action="airtime_slot.changed").exists()
