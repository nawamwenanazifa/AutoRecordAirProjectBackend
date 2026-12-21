"""Data protection: access requests, retention clean-up and client IPs."""
from datetime import date, timedelta

import pytest
from django.apps import apps
from django.core.management import call_command
from django.test import RequestFactory, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import SignInLockout
from accounts.services.personal_data import SOURCES
from core.middleware import client_ip
from core.models import AuditLog
from logs.models import StaffActivityLog
from notifications.models import Notification
from tests.helpers import make_user

pytestmark = pytest.mark.django_db


def _client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def test_every_personal_data_source_exists_and_points_at_a_user():
    User = apps.get_model("accounts.User")
    for _section, model_path, field in SOURCES:
        model = apps.get_model(model_path)
        assert model._meta.get_field(field).related_model is User, (model_path, field)


def test_people_with_records_about_a_user_are_covered():
    """Every model with a required link to a person must be exported or
    deliberately left out. Fails when a new one is added without
    deciding."""
    User = apps.get_model("accounts.User")
    covered = {(m, f) for _s, m, f in SOURCES}
    # Records about the person's work rather than the person, or kept
    # only as the author of an action; reviewed for docs/DATA_PROTECTION.md.
    not_personal = {"created_by", "updated_by", "deleted_by", "restored_by", "decided_by",
                    "cancelled_by", "recorded_by", "reviewed_by", "uploaded_by", "access_granted_by",
                    "actor", "completed_by", "assigned_by", "confirmed_by", "approved_by", "paid_by"}
    missing = []
    for model in apps.get_models():
        for field in model._meta.concrete_fields:
            if getattr(field, "related_model", None) is User and field.name not in not_personal:
                if (model._meta.label, field.name) not in covered and model._meta.app_label in {"hr", "messaging", "notifications", "logs"}:
                    missing.append(f"{model._meta.label}.{field.name}")
    assert missing == [], f"Add to SOURCES or to not_personal: {missing}"


def test_self_service_export():
    from hr.models import Leave

    u = make_user("presenter", phone_number="+256700000001")
    Leave.objects.create(user=u, leave_type="annual", start_date=date.today(), end_date=date.today(), reason="Family")
    r = _client(u).get("/api/v1/auth/me/personal-data/")
    assert r.status_code == 200
    assert "attachment" in r["Content-Disposition"]
    body = r.json()
    assert body["profile"]["phone_number"] == "+256700000001"
    assert "password" not in body["profile"]
    assert body["leave_requests"][0]["reason"] == "Family"
    assert AuditLog.objects.filter(action="privacy.personal_data_exported", entity_id=str(u.pk)).exists()


def test_director_exports_someone_and_others_cannot():
    staff = make_user("presenter")
    assert _client(make_user("director")).get(f"/api/v1/users/{staff.pk}/personal-data/").status_code == 200
    assert _client(make_user("reception")).get(f"/api/v1/users/{staff.pk}/personal-data/").status_code in (403, 404)


@override_settings(ACTIVITY_LOG_RETENTION_DAYS=30, NOTIFICATION_RETENTION_DAYS=10)
def test_retention_deletes_only_what_is_past_its_time():
    u = make_user("presenter")
    old = StaffActivityLog.objects.create(user=u, action="Created data")
    StaffActivityLog._base_manager.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=40))
    recent = StaffActivityLog.objects.create(user=u, action="Created data")
    read_old = Notification.objects.create(recipient=u, title="a", message="m", is_read=True,
                                           read_at=timezone.now() - timedelta(days=11))
    unread = Notification.objects.create(recipient=u, title="b", message="m")
    SignInLockout.objects.create(username="x", locked_until=timezone.now() - timedelta(minutes=1))
    SignInLockout.objects.create(username="y", locked_until=timezone.now() + timedelta(minutes=5))

    call_command("apply_retention", dry_run=True)
    assert StaffActivityLog._base_manager.filter(pk=old.pk).exists()

    call_command("apply_retention")
    assert not StaffActivityLog._base_manager.filter(pk=old.pk).exists()
    assert StaffActivityLog._base_manager.filter(pk=recent.pk).exists()
    assert not Notification._base_manager.filter(pk=read_old.pk).exists()
    assert Notification._base_manager.filter(pk=unread.pk).exists()
    assert list(SignInLockout.objects.values_list("username", flat=True)) == ["y"]
    assert AuditLog.objects.filter(action="privacy.retention_applied").exists()


def test_client_ip_ignores_forged_forwarded_for(settings):
    rf = RequestFactory()
    req = rf.get("/", HTTP_X_FORWARDED_FOR="6.6.6.6, 41.210.1.2", REMOTE_ADDR="172.18.0.5")
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "NUM_PROXIES": 1}
    assert client_ip(req) == "41.210.1.2"
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "NUM_PROXIES": None}
    assert client_ip(req) == "172.18.0.5"
