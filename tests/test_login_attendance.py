"""Signing in clocks staff in; signing out clocks them out."""
from datetime import date, datetime, time
from decimal import Decimal
from unittest import mock
from zoneinfo import ZoneInfo

import pytest
from rest_framework.test import APIClient

from accounts.models import Role
from core.models import AuditLog
from hr.constants import AttendanceStatus
from hr.models import Attendance
from hr.services import update_attendance
from tests.helpers import make_user

pytestmark = pytest.mark.django_db
KLA = ZoneInfo("Africa/Kampala")
PASSWORD = "StrongPass!234"
AJAX = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}


def _at(day, hh, mm=0):
    return mock.patch("django.utils.timezone.now", return_value=datetime(2026, 12, day, hh, mm, tzinfo=KLA))


def _staff(role="presenter", **extra):
    return make_user(role, has_system_access=True, **extra)


def _login(user, password=PASSWORD):
    c = APIClient()
    r = c.post("/api/v1/auth/login/", {"username": user.username, "password": password}, format="json")
    return c, r


def _logout(c):
    r = c.post("/api/v1/auth/logout/", {}, format="json", **AJAX)
    assert r.status_code == 200
    return r.data["clocked_out_at"]


def _shift(user, day):
    return Attendance.objects.get(user=user, date=date(2026, 12, day))


def test_login_clocks_in_and_logout_clocks_out():
    u = _staff()
    with _at(14, 8, 30):
        c, r = _login(u)
        assert r.status_code == 200
        assert _shift(u, 14).check_in == time(8, 30) and _shift(u, 14).check_out is None
    with _at(14, 17):
        assert _logout(c) == "17:00"
    att = _shift(u, 14)
    assert (att.check_out, att.worked_minutes) == (time(17, 0), 510)
    sources = {a.action: a.extra["source"] for a in AuditLog.objects.filter(action__startswith="attendance.")}
    assert sources == {"attendance.clock_in": "login", "attendance.clock_out": "logout"}


def test_signing_back_in_keeps_first_clock_in_and_skips_the_break():
    u = _staff()
    with _at(14, 8):
        c, _ = _login(u)
    with _at(14, 12):
        _logout(c)
    with _at(14, 14):
        c, _ = _login(u)
        assert _shift(u, 14).check_out is None
    with _at(14, 18):
        _logout(c)
    att = _shift(u, 14)
    assert (att.check_in, att.check_out, att.worked_minutes) == (time(8), time(18), 480)
    assert att.is_late is False


def test_second_device_does_not_restart_the_shift():
    u = _staff()
    with _at(14, 8):
        _login(u)
    with _at(14, 11):
        _, r = _login(u)
        assert r.status_code == 200
    assert _shift(u, 14).check_in == time(8)


def test_failed_login_does_not_clock_in():
    u = _staff()
    _, r = _login(u, "wrong")
    assert r.status_code == 401
    assert not Attendance.objects.filter(user=u).exists()


def test_clients_have_no_attendance():
    Role.objects.get_or_create(name="client")
    u = _staff("client")
    c, r = _login(u)
    assert r.status_code == 200
    assert _logout(c) is None
    assert not Attendance.objects.filter(user=u).exists()


def test_on_leave_can_sign_in_but_stays_on_leave():
    u = _staff()
    Attendance.objects.create(user=u, date=date(2026, 12, 14), status=AttendanceStatus.ON_LEAVE)
    with _at(14, 9):
        c, r = _login(u)
        assert r.status_code == 200
        assert _logout(c) is None
    assert _shift(u, 14).check_in is None


def test_night_shift_across_midnight_is_one_shift():
    u = _staff()
    with _at(14, 22):
        c, _ = _login(u)
    with _at(15, 1):
        _logout(c)
    with _at(15, 1, 10):
        c, _ = _login(u)
    with _at(15, 6):
        assert _logout(c) == "06:00"
    assert Attendance.objects.filter(user=u).count() == 1
    assert _shift(u, 14).worked_minutes == 470


def test_forgotten_logout_does_not_block_the_next_day():
    u = _staff()
    with _at(14, 8):
        _login(u)
    with _at(15, 8, 15):
        c, _ = _login(u)
    with _at(15, 17):
        assert _logout(c) == "17:00"
        api = APIClient()
        api.force_authenticate(u)
        assert api.get("/api/v1/hr/attendance/today/").data["state"] == "out"
    assert _shift(u, 14).check_out is None  # left for HR to correct
    assert _shift(u, 15).check_in == time(8, 15)


def test_a_signed_out_token_cannot_clock_out_again():
    u = _staff()
    with _at(14, 8):
        c, r = _login(u)
        old = r.cookies["ara_refresh"].value
        _logout(c)
        _login(u)
        r = APIClient().post("/api/v1/auth/logout/", {"refresh": old}, format="json")
        assert r.status_code == 200 and r.data["clocked_out_at"] is None
    assert _shift(u, 14).check_out is None


def test_attendance_problem_never_blocks_login_or_logout():
    u = _staff()
    with mock.patch("hr.services.attendance_service.clock_in", side_effect=RuntimeError):
        c, r = _login(u)
    assert r.status_code == 200
    with mock.patch("hr.services.attendance_service.clock_out", side_effect=RuntimeError):
        assert _logout(c) is None


def test_two_step_sign_in_clocks_in_only_after_the_code():
    u = _staff()
    with mock.patch("accounts.services.two_factor.two_factor_enabled", return_value=True), \
         mock.patch("accounts.services.two_factor.verify_code", return_value=True):
        _, r = _login(u)
        assert r.data["two_factor_required"] is True
        assert not Attendance.objects.filter(user=u).exists()
        r = APIClient().post("/api/v1/auth/login/2fa/", {"challenge": r.data["challenge"], "code": "123456"}, format="json")
        assert r.status_code == 200, r.data
    assert Attendance.objects.filter(user=u).count() == 1


def test_hr_correction_replaces_time_away_it_no_longer_contains():
    hr, u = _staff("hr_officer"), _staff()
    att = Attendance.objects.create(user=u, date=date(2026, 12, 14), check_in=time(8), check_out=time(18), away_minutes=300)
    assert update_attendance(attendance_id=att.pk, actor=hr, check_out=time(17)).worked_minutes == 240
    assert update_attendance(attendance_id=att.pk, actor=hr, check_out=time(12)).worked_minutes == 240


def test_logout_completes_the_cash_handover_report():
    u = _staff("reception")
    with _at(14, 8):
        c, r = _login(u)
        c.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
    with _at(14, 16):
        api = APIClient()
        api.force_authenticate(u)
        h = api.post("/api/v1/finance/cash-handovers/", {"amount_handed_over": "0"}, format="json")
        assert h.status_code == 201, h.data
        assert h.data["clock_out"] is None and h.data["shift_minutes"] == 480
    with _at(14, 16, 30):
        _logout(c)
        h = api.get(f"/api/v1/finance/cash-handovers/{h.data['id']}/").data
    assert h["clock_out"] == "16:30:00" and h["shift_minutes"] == 510
    assert Decimal(h["amount_handed_over"]) == 0
