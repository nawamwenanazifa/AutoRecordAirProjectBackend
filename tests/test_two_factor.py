"""Two-step sign-in with an authenticator app."""
import time

import pyotp
import pytest
from rest_framework.test import APIClient

from accounts.models import TwoFactorDevice
from core.models import AuditLog
from tests.helpers import make_user

pytestmark = pytest.mark.django_db
PASSWORD = "StrongPass!234"
REQUIRED = ["director", "finance", "accountant"]


@pytest.fixture
def required_roles(settings):
    settings.TWO_FACTOR_REQUIRED_ROLES = REQUIRED


def _login(username, password=PASSWORD):
    return APIClient().post("/api/v1/auth/login/", {"username": username, "password": password}, format="json")


def _bearer(access):
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return c


def _code(secret, offset_steps=0):
    totp = pyotp.TOTP(secret)
    return totp.at(int(time.time()) + offset_steps * totp.interval)


def _enrol(user):
    """Set up 2FA through the API; return (secret, recovery codes, tokens)."""
    c = APIClient()
    c.force_authenticate(user)
    setup = c.post("/api/v1/auth/2fa/setup/").json()
    assert setup["qr_svg"].startswith("<svg") and setup["otpauth_url"].startswith("otpauth://totp/")
    r = c.post("/api/v1/auth/2fa/confirm/", {"code": _code(setup["secret"])}, format="json")
    assert r.status_code == 200, r.content
    return setup["secret"], r.json()["recovery_codes"], r.json()


def _second_step(challenge, code):
    return APIClient().post("/api/v1/auth/login/2fa/", {"challenge": challenge, "code": code}, format="json")


def _err(r):
    return r.json()["error"]["code"]


# ------------------------------------------------------------ set-up

def test_setup_needs_a_correct_first_code():
    u = make_user("presenter")
    c = APIClient()
    c.force_authenticate(u)
    c.post("/api/v1/auth/2fa/setup/")
    r = c.post("/api/v1/auth/2fa/confirm/", {"code": "000000"}, format="json")
    assert r.status_code == 400 and _err(r) == "TWO_FACTOR_CODE_WRONG"
    assert not TwoFactorDevice.objects.get(user=u).confirmed_at


def test_setup_gives_ten_recovery_codes_and_audits():
    u = make_user("presenter")
    _, codes, tokens = _enrol(u)
    assert len(codes) == 10 and len(set(codes)) == 10
    assert tokens["access"] and "refresh" not in tokens
    assert AuditLog.objects.filter(action="auth.two_factor_enabled", entity_id=str(u.pk)).exists()


# ------------------------------------------------------------ sign-in

def test_password_alone_is_not_enough_once_on():
    u = make_user("presenter")
    secret, _, _ = _enrol(u)
    first = _login(u.username)
    assert first.status_code == 200
    body = first.json()
    assert body["two_factor_required"] is True and "access" not in body and "refresh" not in body

    r = _second_step(body["challenge"], _code(secret, offset_steps=1))
    assert r.status_code == 200 and r.json()["access"]
    assert _bearer(r.json()["access"]).get("/api/v1/auth/me/").json()["two_factor_enabled"] is True


def test_wrong_code_is_refused_and_counts_toward_lockout(settings):
    settings.LOGIN_LOCKOUT_THRESHOLD = 3
    u = make_user("presenter")
    secret, _, _ = _enrol(u)
    challenge = _login(u.username).json()["challenge"]
    assert _err(_second_step(challenge, "000000")) == "TWO_FACTOR_CODE_WRONG"
    assert _err(_second_step(challenge, "111111")) == "TWO_FACTOR_CODE_WRONG"
    assert _err(_second_step(challenge, "222222")) == "ACCOUNT_LOCKED"
    assert _err(_second_step(challenge, _code(secret))) == "ACCOUNT_LOCKED"


def test_a_code_works_only_once():
    u = make_user("presenter")
    secret, _, _ = _enrol(u)
    code = _code(secret, offset_steps=1)
    assert _second_step(_login(u.username).json()["challenge"], code).status_code == 200
    again = _second_step(_login(u.username).json()["challenge"], code)
    assert again.status_code == 401


def test_recovery_code_works_once():
    u = make_user("presenter")
    _, codes, _ = _enrol(u)
    assert _second_step(_login(u.username).json()["challenge"], codes[0].lower()).status_code == 200
    assert _second_step(_login(u.username).json()["challenge"], codes[0]).status_code == 401
    status = APIClient()
    status.force_authenticate(u)
    assert status.get("/api/v1/auth/2fa/").json()["recovery_codes_left"] == 9


def test_bad_or_forged_challenge():
    u = make_user("presenter")
    secret, _, _ = _enrol(u)
    r = _second_step("not-a-challenge", _code(secret))
    assert r.status_code == 401 and _err(r) == "TWO_FACTOR_CHALLENGE_EXPIRED"


# --------------------------------------------------- required by role

def test_required_role_must_set_up_before_anything_else(required_roles):
    u = make_user("accountant")
    tokens = _login(u.username).json()
    c = _bearer(tokens["access"])
    me = c.get("/api/v1/auth/me/")
    assert me.status_code == 200
    assert me.json()["two_factor_required"] is True and me.json()["two_factor_enabled"] is False
    blocked = c.get("/api/v1/clients/")
    assert blocked.status_code == 403 and _err(blocked) == "TWO_FACTOR_SETUP_REQUIRED"

    setup = c.post("/api/v1/auth/2fa/setup/").json()
    done = c.post("/api/v1/auth/2fa/confirm/", {"code": _code(setup["secret"])}, format="json").json()
    assert _bearer(done["access"]).get("/api/v1/clients/").status_code == 200


def test_optional_role_is_not_blocked(required_roles):
    u = make_user("presenter")
    tokens = _login(u.username).json()
    assert _bearer(tokens["access"]).get("/api/v1/auth/me/").json()["two_factor_required"] is False
    assert _bearer(tokens["access"]).get("/api/v1/notifications/").status_code == 200


def test_required_role_cannot_turn_it_off(required_roles):
    u = make_user("accountant")
    secret, _, _ = _enrol(u)
    c = APIClient()
    c.force_authenticate(u)
    r = c.post("/api/v1/auth/2fa/disable/", {"password": PASSWORD, "code": _code(secret, 1)}, format="json")
    assert r.status_code == 403 and _err(r) == "TWO_FACTOR_REQUIRED"


def test_optional_user_can_turn_it_off_with_password_and_code():
    u = make_user("presenter")
    secret, _, _ = _enrol(u)
    c = APIClient()
    c.force_authenticate(u)
    bad = c.post("/api/v1/auth/2fa/disable/", {"password": "wrong", "code": _code(secret, 1)}, format="json")
    assert bad.status_code == 400
    ok = c.post("/api/v1/auth/2fa/disable/", {"password": PASSWORD, "code": _code(secret, 1)}, format="json")
    assert ok.status_code == 200
    assert "access" in _login(u.username).json()


def test_director_resets_a_lost_phone():
    u = make_user("presenter")
    _enrol(u)
    director = make_user("director")
    c = APIClient()
    c.force_authenticate(director)
    r = c.post(f"/api/v1/users/{u.pk}/reset-2fa/")
    assert r.status_code == 200, r.content
    assert "access" in _login(u.username).json()
    assert AuditLog.objects.filter(action="user.two_factor_reset", entity_id=str(u.pk)).exists()


def test_only_access_granters_can_reset_someone_elses_2fa():
    u = make_user("presenter")
    _enrol(u)
    c = APIClient()
    c.force_authenticate(make_user("reception"))
    assert c.post(f"/api/v1/users/{u.pk}/reset-2fa/").status_code in (403, 404)
    assert TwoFactorDevice.objects.filter(user=u).exists()


def test_new_recovery_codes_replace_old_ones():
    u = make_user("presenter")
    secret, old, _ = _enrol(u)
    c = APIClient()
    c.force_authenticate(u)
    r = c.post("/api/v1/auth/2fa/recovery-codes/", {"code": _code(secret, 1)}, format="json")
    new = r.json()["recovery_codes"]
    assert len(new) == 10 and not set(new) & set(old)
    assert _second_step(_login(u.username).json()["challenge"], old[1]).status_code == 401
    assert _second_step(_login(u.username).json()["challenge"], new[1]).status_code == 200
