"""Account activation: the Director turns user accounts on and off."""
import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from accounts.models import Role
from core.models import AuditLog
from tests.helpers import make_user

pytestmark = pytest.mark.django_db

PASSWORD = "StrongPass!234"


def _client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def _login(username):
    return APIClient().post(
        "/api/v1/auth/login/", {"username": username, "password": PASSWORD}, format="json"
    )


def test_director_deactivates_and_reactivates_a_user():
    director = make_user("director")
    staff = make_user("presenter")
    c = _client(director)

    r = c.post(f"/api/v1/users/{staff.pk}/deactivate/", {"reason": "Left the station"}, format="json")
    assert r.status_code == 200, r.data
    staff.refresh_from_db()
    assert staff.is_active is False and staff.is_active_staff is False
    assert r.data["is_active"] is False

    r = c.post(f"/api/v1/users/{staff.pk}/reactivate/")
    assert r.status_code == 200, r.data
    staff.refresh_from_db()
    assert staff.is_active is True and staff.is_active_staff is True

    logs = AuditLog.objects.filter(entity_id=str(staff.pk))
    assert set(logs.values_list("action", flat=True)) == {"user.deactivated", "user.reactivated"}
    assert logs.get(action="user.deactivated").extra["reason"] == "Left the station"


def test_only_director_or_admin_by_default():
    staff = make_user("presenter")
    for role in ("station_manager", "hr_officer", "accountant", "presenter"):
        actor = make_user(role)
        r = _client(actor).post(f"/api/v1/users/{staff.pk}/deactivate/")
        assert r.status_code == 403, role
    assert _client(make_user("admin")).post(f"/api/v1/users/{staff.pk}/deactivate/").status_code == 200


def test_director_can_grant_activation_to_another_role_in_settings():
    from accounts.models import RolePermission
    from core.access import bump_access_version

    RolePermission.objects.create(
        role=Role.objects.get(name="station_manager"), code="staff.activate", granted=True
    )
    bump_access_version()
    staff = make_user("presenter")
    r = _client(make_user("station_manager")).post(f"/api/v1/users/{staff.pk}/deactivate/")
    assert r.status_code == 200, r.data


def test_cannot_change_own_status_or_repeat_a_change():
    director = make_user("director")
    assert _client(director).post(f"/api/v1/users/{director.pk}/deactivate/").status_code == 400
    staff = make_user("presenter")
    assert _client(director).post(f"/api/v1/users/{staff.pk}/reactivate/").status_code == 400


def test_deactivated_user_cannot_sign_in_and_open_sessions_end():
    director = make_user("director")
    staff = make_user("presenter")

    login = _login(staff.username)
    assert login.status_code == 200
    refresh = login.data["refresh"]
    access = login.data["access"]

    assert _client(director).post(f"/api/v1/users/{staff.pk}/deactivate/").status_code == 200

    # The refresh token is blacklisted…
    assert BlacklistedToken.objects.filter(token__user=staff).count() == OutstandingToken.objects.filter(user=staff).count()
    assert APIClient().post("/api/v1/auth/login/refresh/", {"refresh": refresh}, format="json").status_code == 401
    # …the access token already issued is refused…
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    assert c.get("/api/v1/auth/me/").status_code == 401
    # …and signing in again is refused with a clear message.
    r = _login(staff.username)
    assert r.status_code == 401
    assert "deactivated" in str(r.data).lower()


def test_status_cannot_be_changed_through_a_plain_edit():
    sm = make_user("station_manager")
    staff = make_user("presenter")
    r = _client(sm).patch(f"/api/v1/users/{staff.pk}/", {"is_active": False}, format="json")
    assert r.status_code == 200
    staff.refresh_from_db()
    assert staff.is_active is True


def test_users_cannot_raise_their_own_access_through_their_profile():
    presenter = make_user("presenter")
    director_role = Role.objects.get(name="director")
    r = _client(presenter).patch(
        "/api/v1/auth/me/",
        {"role_id": director_role.pk, "is_active_staff": False, "first_name": "Ann"},
        format="json",
    )
    assert r.status_code == 200, r.data
    presenter.refresh_from_db()
    assert presenter.role.name == "presenter"
    assert presenter.first_name == "Ann"


def test_director_role_is_handed_out_only_by_director_or_admin():
    sm = make_user("station_manager")
    staff = make_user("presenter")
    director_role = Role.objects.get(name="director")
    r = _client(sm).patch(f"/api/v1/users/{staff.pk}/", {"role_id": director_role.pk}, format="json")
    assert r.status_code == 400
    r = _client(sm).patch(f"/api/v1/users/{sm.pk}/", {"role_id": Role.objects.get(name="presenter").pk}, format="json")
    assert r.status_code == 400
    r = _client(make_user("director")).patch(f"/api/v1/users/{staff.pk}/", {"role_id": director_role.pk}, format="json")
    assert r.status_code == 200, r.data


def test_password_reset_by_manager_is_hashed_and_ends_sessions():
    sm = make_user("station_manager")
    staff = make_user("presenter")
    _login(staff.username)
    r = _client(sm).patch(f"/api/v1/users/{staff.pk}/", {"password": "AnotherStrong!987"}, format="json")
    assert r.status_code == 200, r.data
    staff.refresh_from_db()
    assert staff.check_password("AnotherStrong!987")
    assert not OutstandingToken.objects.filter(user=staff).exclude(blacklistedtoken__isnull=False).exists()
