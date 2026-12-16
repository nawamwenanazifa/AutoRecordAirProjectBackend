"""Employees vs system users: registering an employee creates no login;
access (username, password, role, rights) is granted as its own step."""
import pytest
from rest_framework.test import APIClient

from accounts.models import Role, User, UserPermission
from core.access import user_has_capability
from core.models import AuditLog
from tests.helpers import make_user

pytestmark = pytest.mark.django_db
PASSWORD = "Studio!Strong2026"


def _client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def _login(username, password=PASSWORD):
    return APIClient().post("/api/v1/auth/login/", {"username": username, "password": password}, format="json")


def _register(actor, **extra):
    data = {"first_name": "Amina", "last_name": "Nakato", "employee_id": "EMP-77",
            "username": "amina", "password": PASSWORD, **extra}
    r = _client(actor).post("/api/v1/users/", data, format="json")
    assert r.status_code == 201, r.data
    return User.objects.get(pk=r.data["id"]), r.data


def _grant(actor, emp, role="presenter", username="amina", **extra):
    return _client(actor).post(
        f"/api/v1/users/{emp.pk}/grant-access/",
        {"username": username, "password": PASSWORD, "role_id": Role.objects.get(name=role).pk, **extra},
        format="json",
    )


def test_registering_an_employee_creates_no_login():
    emp, data = _register(make_user("hr_officer"))
    assert data["has_system_access"] is False and data["login_username"] is None
    assert emp.username.startswith("emp-") and not emp.has_usable_password()
    assert _login("amina").status_code == 401
    assert _login(emp.username).status_code == 401
    assert AuditLog.objects.filter(action="employee.registered", entity_id=str(emp.pk)).exists()


def test_employee_without_email_is_fine():
    hr = make_user("hr_officer")
    a, _ = _register(hr, employee_id="E1", email="")
    b, _ = _register(hr, employee_id="E2")
    assert a.email is None and b.email is None


def test_director_grants_access_with_role_and_personal_rights():
    director = make_user("director")
    emp, _ = _register(make_user("hr_officer"))

    r = _grant(director, emp, permissions={"finance.view": True, "airtime.log_completion": False})
    assert r.status_code == 200, r.data
    assert r.data["has_system_access"] is True and r.data["login_username"] == "amina"
    assert r.data["role"]["name"] == "presenter"

    login = _login("amina")
    assert login.status_code == 200, login.data
    emp.refresh_from_db()
    assert user_has_capability(emp, "finance.view")
    assert not user_has_capability(emp, "airtime.log_completion")
    assert emp.access_granted_by == director
    log = AuditLog.objects.get(action="user.access_granted", entity_id=str(emp.pk))
    assert log.extra["role"] == "presenter"


def test_only_access_granters_can_grant():
    emp, _ = _register(make_user("hr_officer"))
    for role in ("hr_officer", "station_manager", "presenter"):
        assert _grant(make_user(role), emp).status_code == 403, role
    assert _grant(make_user("admin"), emp).status_code == 200


def test_grant_checks_username_password_and_state():
    director = make_user("director")
    hr = make_user("hr_officer")
    taken = make_user("presenter")
    emp, _ = _register(hr)

    assert _grant(director, emp, username=taken.username).status_code == 400
    assert _grant(director, emp, username="emp-sneaky").status_code == 400
    r = _client(director).post(
        f"/api/v1/users/{emp.pk}/grant-access/",
        {"username": "amina", "password": "123", "role_id": Role.objects.get(name="presenter").pk},
        format="json",
    )
    assert r.status_code == 400
    assert _grant(director, emp).status_code == 200
    assert _grant(director, emp, username="amina2").status_code == 400  # already has access
    assert _grant(director, director).status_code == 400  # self

    gone, _ = _register(hr, employee_id="EMP-78")
    _client(director).post(f"/api/v1/users/{gone.pk}/deactivate/", {"reason": "left"}, format="json")
    assert _grant(director, gone, username="gone1").status_code == 400


def test_revoking_access_keeps_the_employee_and_ends_sessions():
    director = make_user("director")
    emp, _ = _register(make_user("hr_officer"))
    _grant(director, emp, permissions={"finance.view": True})
    access = _login("amina").data["access"]

    r = _client(director).post(f"/api/v1/users/{emp.pk}/revoke-access/", {"reason": "Moved to field work"}, format="json")
    assert r.status_code == 200, r.data
    assert r.data["has_system_access"] is False and r.data["is_active_staff"] is True

    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    assert c.get("/api/v1/auth/me/").status_code == 401
    assert _login("amina").status_code == 401
    assert not UserPermission.objects.filter(user=emp).exists()
    assert User.objects.filter(pk=emp.pk, is_active_staff=True).exists()


def test_reset_password():
    director = make_user("director")
    emp, _ = _register(make_user("hr_officer"))
    _grant(director, emp)
    r = _client(director).post(f"/api/v1/users/{emp.pk}/set-password/", {"password": "NewStudio!Pass99"}, format="json")
    assert r.status_code == 200, r.data
    assert _login("amina", "NewStudio!Pass99").status_code == 200
    assert _login("amina").status_code == 401
    other, _ = _register(make_user("hr_officer"), employee_id="X9")
    r = _client(director).post(f"/api/v1/users/{other.pk}/set-password/", {"password": "NewStudio!Pass99"}, format="json")
    assert r.status_code == 400


def test_role_of_a_system_user_changes_only_with_grant_right():
    director = make_user("director")
    sm = make_user("station_manager")
    emp, _ = _register(make_user("hr_officer"))
    finance = Role.objects.get(name="finance")
    # Before access, HR-style role (position) edits are fine.
    assert _client(sm).patch(f"/api/v1/users/{emp.pk}/", {"role_id": finance.pk}, format="json").status_code == 200
    _grant(director, emp)
    assert _client(sm).patch(f"/api/v1/users/{emp.pk}/", {"role_id": finance.pk}, format="json").status_code == 400
    assert _client(director).patch(f"/api/v1/users/{emp.pk}/", {"role_id": finance.pk}, format="json").status_code == 200


def test_list_filters_by_system_access_and_employees_cannot_be_deleted():
    director = make_user("director")
    emp, _ = _register(make_user("hr_officer"))
    c = _client(director)
    ids = {u["id"] for u in c.get("/api/v1/users/?has_system_access=false&page_size=100").data["results"]}
    assert emp.pk in ids and director.pk not in ids
    assert c.delete(f"/api/v1/users/{emp.pk}/").status_code == 405


def test_employee_without_access_has_no_rights_even_with_a_role():
    emp = User.objects.create_user(username="x1", role=Role.objects.get(name="director"))
    assert emp.has_system_access is False
    assert not user_has_capability(emp, "staff.manage")


def test_existing_users_keep_access_after_migration():
    from importlib import import_module

    from django.apps import apps

    mig = import_module("accounts.migrations.0011_employee_system_access")
    u = make_user("presenter")
    User.objects.filter(pk=u.pk).update(has_system_access=False)
    nologin = User.objects.create_user(username="nolog")
    mig.existing_logins_keep_access(apps, None)
    assert User.objects.get(pk=u.pk).has_system_access is True
    assert User.objects.get(pk=nologin.pk).has_system_access is False
