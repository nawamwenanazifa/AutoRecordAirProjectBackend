"""The System users list, creating a user in one step, loading a whole
list, and who may act on an administrator's account."""
import io

import pytest
from django.contrib.auth import authenticate
from django.core.management import CommandError, call_command
from rest_framework.test import APIClient

from accounts.models import Role, User, UserPermission
from core.models import AuditLog
from tests.helpers import make_user

pytestmark = pytest.mark.django_db
URL = "/api/v1/users/system-users/"
PASSWORD = "Studio!Strong2026"


def _client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def _names(response):
    assert response.status_code == 200, response.data
    return {row["login_username"] or row["username"] for row in response.data["results"]}


def _new(role="admin", **extra):
    return {
        "first_name": "Dev", "last_name": "Eloper", "phone_number": "0772 123456",
        "job_title": "System developer", "username": "dev.eloper", "password": PASSWORD,
        "role_id": Role.objects.get(name=role).pk, **extra,
    }


# --- the list ---------------------------------------------------------------

def test_list_shows_system_users_and_marks_administrators():
    director, admin, cashier = make_user("director"), make_user("admin"), make_user("reception")
    root = User.objects.create_superuser("root", "root@example.test", PASSWORD)
    employee = make_user("presenter")
    User.objects.filter(pk=employee.pk).update(has_system_access=False)

    api = _client(director)
    assert _names(api.get(URL)) == {director.username, admin.username, cashier.username, root.username}
    assert _names(api.get(URL, {"administrator": "true"})) == {admin.username, root.username}
    assert _names(api.get(URL, {"administrator": "false"})) == {director.username, cashier.username}
    assert _names(api.get(URL, {"search": cashier.username})) == {cashier.username}

    row = next(r for r in api.get(URL).data["results"] if r["id"] == admin.pk)
    assert row["is_administrator"] is True
    assert row["role_display"] == "System Administrator"
    assert row["two_factor_enabled"] is False and row["last_login"] is None


@pytest.mark.parametrize("role", ["station_manager", "hr_officer", "accountant", "reception"])
def test_only_the_director_and_admin_see_or_add_users(role):
    api = _client(make_user(role))
    assert api.get(URL).status_code == 403
    assert api.post(URL, _new("reception"), format="json").status_code == 403


# --- one step ---------------------------------------------------------------

def test_director_creates_an_administrator_who_can_sign_in():
    r = _client(make_user("director")).post(URL, _new(), format="json")
    assert r.status_code == 201, r.data
    assert r.data["is_administrator"] is True and r.data["job_title"] == "System developer"
    assert "password" not in r.data
    user = authenticate(username="dev.eloper", password=PASSWORD)
    assert user is not None and user.can_sign_in
    assert not user.is_superuser and not user.is_staff
    assert AuditLog.objects.filter(action="user.access_granted", entity_id=str(user.pk)).exists()


@pytest.mark.parametrize("bad", [{"password": "short"}, {"username": "has space"}, {"role_id": None}])
def test_a_mistake_leaves_no_half_made_employee(bad):
    director = make_user("director")
    r = _client(director).post(URL, _new(**bad), format="json")
    assert r.status_code == 400, r.data
    assert User.objects.count() == 1


# --- administrators' accounts are protected ----------------------------------

@pytest.mark.parametrize("target_role", ["admin", "director"])
def test_a_delegated_right_cannot_be_used_on_an_administrator(target_role):
    manager = make_user("station_manager")
    for code in ("staff.grant_access", "staff.activate"):
        UserPermission.objects.create(user=manager, permission_code=code, granted=True)
    target, cashier = make_user(target_role), make_user("reception")
    User.objects.filter(pk=target.pk).update(email="boss@station.co.ug")
    api = _client(manager)

    for path, body in [
        ("set-password", {"password": PASSWORD}),
        ("revoke-access", {"reason": "x"}),
        ("deactivate", {"reason": "x"}),
        ("reset-2fa", {}),
    ]:
        assert api.post(f"/api/v1/users/{target.pk}/{path}/", body, format="json").status_code == 403, path
    for body in ({"email": "mine@station.co.ug"}, {"role_id": Role.objects.get(name="reception").pk}):
        r = api.patch(f"/api/v1/users/{target.pk}/", body, format="json")
        assert r.status_code == 400 and "email or role of this account" in str(r.data), body
    target.refresh_from_db()
    assert target.can_sign_in and target.role.name == target_role

    # Everyday edits, and other people's accounts, still work.
    assert api.patch(
        f"/api/v1/users/{target.pk}/", {"email": target.email, "job_title": "Head"}, format="json",
    ).status_code == 200
    assert api.post(f"/api/v1/users/{cashier.pk}/set-password/", {"password": PASSWORD}, format="json").status_code == 200


def test_an_admin_can_reset_another_admin():
    r = _client(make_user("admin")).post(
        f"/api/v1/users/{make_user('admin').pk}/set-password/", {"password": PASSWORD}, format="json",
    )
    assert r.status_code == 200, r.data


# --- the whole list -----------------------------------------------------------

HEAD = "first_name,last_name,username,role,email,phone_number,job_title\n"


def _run(tmp_path, text, **options):
    path = tmp_path / "users.csv"
    path.write_text(text, encoding="utf-8-sig")
    out = io.StringIO()
    call_command("create_users", str(path), stdout=out, **options)
    return out.getvalue()


def test_create_users_makes_working_logins_and_can_run_again(tmp_path):
    text = HEAD + (
        "Dev,Eloper,dev,System Administrator,dev@station.co.ug,0772 123456,System developer\n"
        "Main,Tainer,maint,admin,,,System maintenance\n"
    )
    assert "2 to create" in _run(tmp_path, text, check=True)
    assert not User.objects.exists()

    out = _run(tmp_path, text)
    dev = User.objects.get(username="dev")
    assert dev.role.name == "admin" and dev.phone_number == "+256772123456"
    password = next(line for line in out.splitlines() if line.strip().startswith("dev ")).split()[1]
    assert authenticate(username="dev", password=password) == dev
    assert User.objects.get(username="maint").email is None

    again = _run(tmp_path, text + "Cash,Ier,cash,Reception / Front Desk / Cashier,,,\n")
    assert "Skipped dev" in again and "Created 1" in again
    assert authenticate(username="dev", password=password) == dev


def test_create_users_saves_nothing_if_any_row_is_wrong(tmp_path):
    text = HEAD + (
        "Good,Person,good,Director,,,\n"
        "Bad,Role,badrole,Wizard,,,\n"
        "Bad,Phone,badphone,Presenter,,12,\n"
        "Bad,Name,bad name,Presenter,,,\n"
        "Twice,Person,GOOD,Presenter,,,\n"
    )
    with pytest.raises(CommandError) as err:
        _run(tmp_path, text)
    for expected in ("Line 3: unknown role", "Line 4: phone_number", "Line 5: username", "Line 6: username GOOD"):
        assert expected in str(err.value)
    assert not User.objects.exists()


def test_create_users_accepts_the_example_columns_and_excel_semicolons(tmp_path):
    out = _run(tmp_path, HEAD.replace(",", ";") + "Dev;Eloper;dev;admin;;;\n")
    assert "Created 1" in out
    with pytest.raises(CommandError, match="Missing: role"):
        _run(tmp_path, "first_name,last_name,username\nA,B,c\n")


def test_signing_in_is_shown_as_the_last_sign_in():
    cashier = make_user("reception")
    r = APIClient().post(
        "/api/v1/auth/login/", {"username": cashier.username, "password": "StrongPass!234"}, format="json",
    )
    assert r.status_code == 200, r.data
    row = _client(make_user("director")).get(URL, {"search": cashier.username}).data["results"][0]
    assert row["last_login"] is not None
