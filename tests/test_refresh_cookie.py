"""The refresh token lives only in an HttpOnly cookie."""
import pytest
from rest_framework.test import APIClient

from tests.helpers import make_user

pytestmark = pytest.mark.django_db
PASSWORD = "StrongPass!234"
REFRESH = "/api/v1/auth/login/refresh/"


def _browser():
    """A client that keeps cookies, like a browser."""
    c = APIClient()
    return c


def _sign_in(c, user):
    r = c.post("/api/v1/auth/login/", {"username": user.username, "password": PASSWORD}, format="json")
    assert r.status_code == 200
    return r


def test_cookie_refresh_rotates_and_needs_the_header():
    c = _browser()
    first = _sign_in(c, make_user("presenter")).cookies["ara_refresh"].value

    # Without X-Requested-With the cookie is ignored (cross-site form posts).
    assert c.post(REFRESH, {}, format="json").status_code == 401

    r = c.post(REFRESH, {}, format="json", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
    assert r.status_code == 200 and r.json()["access"] and "refresh" not in r.json()
    second = r.cookies["ara_refresh"].value
    assert second != first

    # The rotated-out token is dead.
    assert APIClient().post(REFRESH, {"refresh": first}, format="json").status_code == 401


def test_logout_revokes_and_clears_the_cookie():
    c = _browser()
    token = _sign_in(c, make_user("presenter")).cookies["ara_refresh"].value
    r = c.post("/api/v1/auth/logout/", {}, format="json", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
    assert r.status_code == 200
    assert r.cookies["ara_refresh"].value == "" and r.cookies["ara_refresh"]["max-age"] == 0
    assert APIClient().post(REFRESH, {"refresh": token}, format="json").status_code == 401


def test_logout_without_a_session_still_succeeds():
    assert APIClient().post("/api/v1/auth/logout/", {}, format="json").status_code == 200
