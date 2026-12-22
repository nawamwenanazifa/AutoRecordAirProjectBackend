"""Staff clock-in / clock-out and the attendance board."""
from datetime import datetime, timedelta
from unittest import mock
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from core.models import AuditLog
from hr.constants import AttendanceStatus
from hr.models import Attendance
from tests.helpers import make_user

pytestmark = pytest.mark.django_db
KLA = ZoneInfo("Africa/Kampala")


def _client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def _at(y, m, d, hh, mm):
    return mock.patch("django.utils.timezone.now", return_value=datetime(y, m, d, hh, mm, tzinfo=KLA))


def test_clock_in_then_out_uses_server_time_and_is_audited():
    staff = make_user("presenter")
    c = _client(staff)

    with _at(2026, 12, 14, 8, 45):
        r = c.get("/api/v1/hr/attendance/today/")
        assert r.data["state"] == "not_in"
        r = c.post("/api/v1/hr/attendance/clock-in/", {"check_in": "06:00"}, format="json")
        assert r.status_code == 201, r.data
        assert r.data["state"] == "in"
        assert r.data["record"]["check_in"] == "08:45:00"  # client time ignored
        assert r.data["record"]["is_late"] is False

    with _at(2026, 12, 14, 17, 15):
        r = c.post("/api/v1/hr/attendance/clock-out/")
        assert r.status_code == 200, r.data
        assert r.data["state"] == "out"
        assert r.data["record"]["worked_minutes"] == 510

    assert set(AuditLog.objects.filter(actor_id=staff.pk).values_list("action", flat=True)) >= {
        "attendance.clock_in", "attendance.clock_out",
    }


def test_late_arrival_is_flagged():
    staff = make_user("presenter")
    with _at(2026, 12, 14, 9, 30):
        r = _client(staff).post("/api/v1/hr/attendance/clock-in/")
    assert r.data["record"]["is_late"] is True
    assert r.data["record"]["status"] == AttendanceStatus.LATE


def test_no_double_clock_in_or_out_without_in_and_day_can_resume():
    staff = make_user("presenter")
    c = _client(staff)
    with _at(2026, 12, 14, 8, 0):
        assert c.post("/api/v1/hr/attendance/clock-out/").status_code == 422
        assert c.post("/api/v1/hr/attendance/clock-in/").status_code == 201
        assert c.post("/api/v1/hr/attendance/clock-in/").status_code == 422
    with _at(2026, 12, 14, 12, 0):
        assert c.post("/api/v1/hr/attendance/clock-out/").status_code == 200
    with _at(2026, 12, 14, 13, 0):
        # Clocking in again reopens the day; the hour away is not worked time.
        r = c.post("/api/v1/hr/attendance/clock-in/")
        assert r.status_code == 201 and r.data["state"] == "in"
        assert r.data["record"]["check_in"] == "08:00:00"
    with _at(2026, 12, 14, 17, 0):
        r = c.post("/api/v1/hr/attendance/clock-out/")
        assert r.data["record"]["away_minutes"] == 60
        assert r.data["record"]["worked_minutes"] == 480


def test_night_shift_clocks_out_after_midnight():
    staff = make_user("presenter")
    c = _client(staff)
    with _at(2026, 12, 14, 22, 0):
        c.post("/api/v1/hr/attendance/clock-in/")
    with _at(2026, 12, 15, 6, 0):
        assert c.get("/api/v1/hr/attendance/today/").data["state"] == "in"
        r = c.post("/api/v1/hr/attendance/clock-out/")
        assert r.status_code == 200
        assert r.data["record"]["date"] == "2026-12-14"
        assert r.data["record"]["worked_minutes"] == 480
        assert r.data["state"] == "not_in"  # nothing open; free to start today's shift


def test_on_leave_cannot_clock_in():
    staff = make_user("presenter")
    with _at(2026, 12, 14, 8, 0):
        Attendance.objects.create(user=staff, date=timezone.localdate(), status=AttendanceStatus.ON_LEAVE)
        r = _client(staff).post("/api/v1/hr/attendance/clock-in/")
    assert r.status_code == 422


def test_staff_see_only_their_own_records():
    a, b = make_user("presenter"), make_user("presenter")
    with _at(2026, 12, 14, 8, 0):
        _client(a).post("/api/v1/hr/attendance/clock-in/")
        _client(b).post("/api/v1/hr/attendance/clock-in/")
    rows = _client(a).get("/api/v1/hr/attendance/").data
    rows = rows.get("results", rows)
    assert {r["user"] for r in rows} == {a.pk}
    assert len(_client(make_user("hr_officer")).get("/api/v1/hr/attendance/").data["results"]) >= 2


def test_board_shows_everyone_for_management_only():
    early, late, absent = make_user("presenter"), make_user("producer"), make_user("reception")
    with _at(2026, 12, 14, 8, 0):
        _client(early).post("/api/v1/hr/attendance/clock-in/")
    with _at(2026, 12, 14, 10, 0):
        _client(late).post("/api/v1/hr/attendance/clock-in/")

    assert _client(early).get("/api/v1/hr/attendance/board/?date=2026-12-14").status_code == 403

    r = _client(make_user("director")).get("/api/v1/hr/attendance/board/?date=2026-12-14")
    assert r.status_code == 200
    states = {row["user"]: row["state"] for row in r.data["rows"]}
    assert states[early.pk] == "in" and states[late.pk] == "in"
    assert states[absent.pk] == "not_in"
    assert r.data["summary"]["in"] == 2 and r.data["summary"]["late"] == 1

    assert _client(make_user("director")).get("/api/v1/hr/attendance/board/?date=bad").status_code == 400


def test_deactivated_staff_leave_the_board():
    gone = make_user("presenter", is_active=False, is_active_staff=False)
    r = _client(make_user("director")).get("/api/v1/hr/attendance/board/")
    assert gone.pk not in {row["user"] for row in r.data["rows"]}


def test_hr_clocks_in_an_employee_without_a_login():
    hr = make_user("hr_officer")
    emp = make_user(None, has_system_access=False)
    with _at(2026, 12, 14, 8, 10):
        r = _client(hr).post("/api/v1/hr/attendance/clock-in/", {"user": emp.pk}, format="json")
        assert r.status_code == 201, r.data
        assert r.data["user"] == emp.pk and r.data["record"]["check_in"] == "08:10:00"
        # Someone without hr.record_attendance cannot do it for others.
        r = _client(make_user("presenter")).post("/api/v1/hr/attendance/clock-in/", {"user": emp.pk}, format="json")
        assert r.status_code == 403
    with _at(2026, 12, 14, 16, 10):
        r = _client(hr).post("/api/v1/hr/attendance/clock-out/", {"user": emp.pk}, format="json")
        assert r.status_code == 200, r.data
        assert r.data["record"]["worked_minutes"] == 480
    att = Attendance.objects.get(user=emp)
    assert att.recorded_by == hr
    board = _client(hr).get("/api/v1/hr/attendance/board/?date=2026-12-14").data
    row = next(x for x in board["rows"] if x["user"] == emp.pk)
    assert row["has_system_access"] is False and row["state"] == "out"
