"""Account lockout, forgot-password and change-password."""
import re
from datetime import timedelta

import pytest
from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from accounts.models import SignInLockout
from core.models import AuditLog
from tests.helpers import make_user

pytestmark = pytest.mark.django_db
PASSWORD = "StrongPass!234"
NEW_PASSWORD = "Fresh-Studio-2027"


def _user(**extra):
    return make_user("accountant", has_system_access=True, **extra)


def _login(username, password=PASSWORD):
    return APIClient().post("/api/v1/auth/login/", {"username": username, "password": password}, format="json")


def _code(response):
    return response.json()["error"]["code"]


# ------------------------------------------------------------- lockout

@override_settings(LOGIN_LOCKOUT_THRESHOLD=3, LOGIN_LOCKOUT_MINUTES=15)
def test_wrong_passwords_lock_the_account_even_for_the_right_password():
    u = _user()
    assert _code(_login(u.username, "nope-1")) == "INVALID_CREDENTIALS"
    assert _code(_login(u.username, "nope-2")) == "INVALID_CREDENTIALS"
    third = _login(u.username, "nope-3")
    assert third.status_code == 401 and _code(third) == "ACCOUNT_LOCKED"
    assert "15 minutes" in third.json()["error"]["message"]
    assert _code(_login(u.username)) == "ACCOUNT_LOCKED"
    assert AuditLog.objects.filter(action="auth.account_locked", entity_id=str(u.pk)).exists()


@override_settings(LOGIN_LOCKOUT_THRESHOLD=3)
def test_lock_expires():
    u = _user()
    for i in range(3):
        _login(u.username, f"nope-{i}")
    SignInLockout.objects.filter(username=u.username.lower()).update(
        locked_until=timezone.now() - timedelta(seconds=1)
    )
    assert _login(u.username).status_code == 200


@override_settings(LOGIN_LOCKOUT_THRESHOLD=3)
def test_success_clears_the_count():
    u = _user()
    _login(u.username, "nope-1")
    _login(u.username, "nope-2")
    assert _login(u.username).status_code == 200
    assert _code(_login(u.username, "nope-3")) == "INVALID_CREDENTIALS"


@override_settings(LOGIN_LOCKOUT_THRESHOLD=3)
def test_unknown_usernames_lock_the_same_way():
    """The lock message must not reveal which usernames exist."""
    for i in range(3):
        last = _login("nobody-here", f"nope-{i}")
    assert _code(last) == "ACCOUNT_LOCKED"


@override_settings(LOGIN_LOCKOUT_THRESHOLD=3)
def test_lockout_is_per_username_ignoring_case():
    u = _user()
    other = _user()
    for i in range(3):
        _login(u.username.upper(), f"nope-{i}")
    assert _code(_login(u.username)) == "ACCOUNT_LOCKED"
    assert _login(other.username).status_code == 200


@override_settings(LOGIN_LOCKOUT_THRESHOLD=3)
def test_director_password_reset_unlocks():
    u = _user()
    for i in range(3):
        _login(u.username, f"nope-{i}")
    director = make_user("director", has_system_access=True)
    c = APIClient()
    c.force_authenticate(director)
    r = c.post(f"/api/v1/users/{u.pk}/set-password/", {"password": NEW_PASSWORD}, format="json")
    assert r.status_code == 200, r.content
    assert _login(u.username, NEW_PASSWORD).status_code == 200


# ----------------------------------------------------- forgot password

def _request_reset(email):
    return APIClient().post("/api/v1/auth/password/reset/", {"email": email}, format="json")


def _link_parts():
    body = mail.outbox[-1].body
    m = re.search(r"/reset-password\?uid=([^&\s]+)&token=(\S+)", body)
    return m.group(1), m.group(2)


def _confirm(uid, token, password=NEW_PASSWORD):
    return APIClient().post(
        "/api/v1/auth/password/reset/confirm/", {"uid": uid, "token": token, "password": password}, format="json"
    )


@override_settings(FRONTEND_URL="https://app.example.com")
def test_reset_link_sets_a_new_password_and_ends_sessions():
    u = _user()
    assert _login(u.username).status_code == 200  # an open session
    r = _request_reset(u.email.upper())
    assert r.status_code == 200
    assert len(mail.outbox) == 1 and mail.outbox[0].to == [u.email]
    assert "https://app.example.com/reset-password?uid=" in mail.outbox[0].body
    uid, token = _link_parts()

    assert _confirm(uid, token).status_code == 200
    assert _login(u.username).status_code == 401
    assert _login(u.username, NEW_PASSWORD).status_code == 200
    open_tokens = OutstandingToken.objects.filter(user=u)
    assert BlacklistedToken.objects.filter(token__in=open_tokens).count() >= 1
    assert AuditLog.objects.filter(action="auth.password_reset_completed", entity_id=str(u.pk)).exists()


def test_reset_link_works_once():
    u = _user()
    _request_reset(u.email)
    uid, token = _link_parts()
    assert _confirm(uid, token).status_code == 200
    again = _confirm(uid, token, "Another-Strong-2028")
    assert again.status_code == 400 and _code(again) == "RESET_LINK_INVALID"


def test_reset_rejects_weak_password_and_keeps_link_valid():
    u = _user()
    _request_reset(u.email)
    uid, token = _link_parts()
    weak = _confirm(uid, token, "12345")
    assert weak.status_code == 400 and _code(weak) == "PASSWORD_INVALID"
    assert _confirm(uid, token).status_code == 200


def test_reset_request_does_not_reveal_unknown_addresses():
    u = _user()
    known = _request_reset(u.email)
    unknown = _request_reset("stranger@example.test")
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
    assert len(mail.outbox) == 1


def test_no_reset_email_for_employees_without_system_access():
    emp = make_user("accountant", has_system_access=False)  # employee record, no login
    _request_reset(emp.email)
    assert mail.outbox == []


def test_bad_or_tampered_link():
    u = _user()
    _request_reset(u.email)
    uid, token = _link_parts()
    assert _code(_confirm(uid, token[:-2] + "xx")) == "RESET_LINK_INVALID"
    assert _code(_confirm("garbage", token)) == "RESET_LINK_INVALID"


@override_settings(LOGIN_LOCKOUT_THRESHOLD=3)
def test_reset_clears_a_lockout():
    u = _user()
    for i in range(3):
        _login(u.username, f"nope-{i}")
    _request_reset(u.email)
    assert _confirm(*_link_parts()).status_code == 200
    assert _login(u.username, NEW_PASSWORD).status_code == 200


# ----------------------------------------------------- change password

def _signed_in(user):
    r = _login(user.username)
    tokens = {**r.json(), "refresh": r.cookies["ara_refresh"].value}
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return c, tokens


def test_change_own_password():
    u = _user()
    c, old = _signed_in(u)
    r = c.post("/api/v1/auth/password/change/",
               {"current_password": PASSWORD, "new_password": NEW_PASSWORD}, format="json")
    assert r.status_code == 200 and r.json()["access"] and "refresh" not in r.json()
    # The old refresh token no longer works; the new one does.
    refresh = APIClient().post("/api/v1/auth/login/refresh/", {"refresh": old["refresh"]}, format="json")
    assert refresh.status_code == 401
    ok = APIClient().post("/api/v1/auth/login/refresh/", {"refresh": r.cookies["ara_refresh"].value}, format="json")
    assert ok.status_code == 200
    assert _login(u.username, NEW_PASSWORD).status_code == 200
    assert AuditLog.objects.filter(action="auth.password_changed", entity_id=str(u.pk)).exists()


def test_change_password_needs_the_current_one():
    u = _user()
    c, _ = _signed_in(u)
    r = c.post("/api/v1/auth/password/change/",
               {"current_password": "wrong", "new_password": NEW_PASSWORD}, format="json")
    assert r.status_code == 400 and _code(r) == "CURRENT_PASSWORD_WRONG"
    assert _login(u.username).status_code == 200


def test_change_password_needs_sign_in():
    r = APIClient().post("/api/v1/auth/password/change/",
                         {"current_password": PASSWORD, "new_password": NEW_PASSWORD}, format="json")
    assert r.status_code == 401
