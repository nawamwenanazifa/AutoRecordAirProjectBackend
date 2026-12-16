"""Settings → access rights: the toggles change what the API enforces."""
import pytest
from rest_framework.test import APIClient

from core.access import CAPABILITIES
from core.models import AuditLog
from tests.helpers import make_user

pytestmark = pytest.mark.django_db

PROGRAMS = "/api/v1/programs/"


def _client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def _role_toggle(admin, role, code, granted):
    return _client(admin).post(
        "/api/v1/permissions/roles/toggle/", {"role": role, "code": code, "granted": granted}, format="json",
    )


def test_catalog_lists_every_capability_with_defaults():
    r = _client(make_user("presenter")).get("/api/v1/permissions/catalog/")
    assert r.status_code == 200
    codes = {row["code"] for row in r.data}
    assert codes == {c.code for c in CAPABILITIES}
    review = next(row for row in r.data if row["code"] == "requisition.review")
    assert set(review["default_roles"]) == {"finance", "finance_manager"}


def test_matrix_shows_defaults_and_only_admins_may_read_it():
    director = make_user("director")
    r = _client(director).get("/api/v1/permissions/roles/")
    assert r.status_code == 200
    assert r.data["matrix"]["station_manager"]["requisition.approve"] == {
        "granted": True, "source": "default", "default": True, "locked": False,
    }
    assert r.data["matrix"]["presenter"]["requisition.approve"]["granted"] is False
    assert _client(make_user("finance")).get("/api/v1/permissions/roles/").status_code == 403


def test_role_revoke_blocks_the_api_and_reset_restores_it():
    admin = make_user("admin")
    pd = make_user("programs_director")
    payload = {"name": "x"}  # validation errors still prove the gate let us through

    assert _client(pd).post(PROGRAMS, payload, format="json").status_code != 403

    r = _role_toggle(admin, "programs_director", "program.create", False)
    assert r.status_code == 200 and r.data["source"] == "role"
    assert _client(pd).post(PROGRAMS, payload, format="json").status_code == 403
    me = _client(pd).get("/api/v1/auth/me/").data
    assert "program.create" not in me["permissions"]

    r = _role_toggle(admin, "programs_director", "program.create", None)
    assert r.data["source"] == "default" and r.data["granted"] is True
    assert _client(pd).post(PROGRAMS, payload, format="json").status_code != 403
    assert AuditLog.objects.filter(action="role_permission.revoked").exists()


def test_role_grant_opens_the_api_for_that_role():
    admin = make_user("admin")
    presenter = make_user("presenter")
    assert _client(presenter).get("/api/v1/logs/audit/").status_code == 403
    _role_toggle(admin, "presenter", "logs.audit", True)
    assert _client(presenter).get("/api/v1/logs/audit/").status_code == 200


def test_user_override_beats_role_and_shows_its_source():
    admin = make_user("admin")
    sm = make_user("station_manager")
    c = _client(admin)
    r = c.post("/api/v1/permissions/toggle/",
               {"user_id": sm.pk, "permission_code": "logs.audit", "granted": False}, format="json")
    assert r.status_code == 200 and r.data["granted"] is False
    assert _client(sm).get("/api/v1/logs/audit/").status_code == 403

    row = next(x for x in c.get(f"/api/v1/permissions/user/{sm.pk}/").data["capabilities"]
               if x["code"] == "logs.audit")
    assert row == {**row, "role_granted": True, "override": False, "granted": False}

    c.post("/api/v1/permissions/toggle/",
           {"user_id": sm.pk, "permission_code": "logs.audit", "granted": None}, format="json")
    assert _client(sm).get("/api/v1/logs/audit/").status_code == 200


def test_settings_access_cannot_be_removed_from_director_or_admin():
    admin = make_user("admin")
    r = _role_toggle(admin, "director", "system.manage_permissions", False)
    assert r.status_code == 409
    assert _role_toggle(admin, "station_manager", "system.manage_permissions", True).status_code == 200


def test_unknown_code_and_old_role_flags_endpoint_are_refused():
    admin = make_user("admin")
    assert _role_toggle(admin, "presenter", "programs.create_program", True).status_code == 400
    role_id = make_user("presenter").role_id
    r = _client(admin).patch(f"/api/v1/roles/{role_id}/update_permissions/", {"can_view": False}, format="json")
    assert r.status_code == 410
