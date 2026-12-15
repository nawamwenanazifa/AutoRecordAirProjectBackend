"""Staff deactivate / reactivate (frontend Employees page)."""
import pytest
from rest_framework.test import APIClient

from core.models import AuditLog
from tests.helpers import make_user

pytestmark = pytest.mark.django_db


def _client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def test_station_manager_deactivates_and_reactivates_staff():
    sm = make_user("station_manager")
    staff = make_user("presenter")
    c = _client(sm)

    r = c.post(f"/api/v1/users/{staff.pk}/deactivate/")
    assert r.status_code == 200, r.data
    staff.refresh_from_db()
    assert staff.is_active is False and staff.is_active_staff is False

    r = c.post(f"/api/v1/users/{staff.pk}/reactivate/")
    assert r.status_code == 200, r.data
    staff.refresh_from_db()
    assert staff.is_active is True and staff.is_active_staff is True
    assert set(
        AuditLog.objects.filter(entity_id=str(staff.pk)).values_list("action", flat=True)
    ) == {"user.deactivated", "user.reactivated"}


def test_cannot_deactivate_self_and_others_are_refused():
    sm = make_user("station_manager")
    assert _client(sm).post(f"/api/v1/users/{sm.pk}/deactivate/").status_code == 400
    presenter = make_user("presenter")
    assert _client(presenter).post(f"/api/v1/users/{sm.pk}/deactivate/").status_code == 403
