import pytest

from core.models import AuditLog, AuditLogImmutable
from core.services.audit import record_audit_log
from tests.helpers import make_user


@pytest.mark.django_db
def test_audit_rows_are_stored_and_cannot_change():
    actor = make_user("finance")
    row = record_audit_log(actor=actor, action="test.done", entity="x.Y", entity_id=42, extra={"n": 1})
    stored = AuditLog.objects.get(pk=row.pk)
    assert stored.actor == actor and stored.actor_role == "finance" and stored.entity_id == "42"

    stored.action = "tampered"
    with pytest.raises(AuditLogImmutable):
        stored.save()
    with pytest.raises(AuditLogImmutable):
        stored.delete()
    with pytest.raises(AuditLogImmutable):
        AuditLog.objects.filter(pk=row.pk).update(action="tampered")
    with pytest.raises(AuditLogImmutable):
        AuditLog.objects.all().delete()


@pytest.mark.django_db
def test_audit_api_filters_by_entity():
    from rest_framework.test import APIClient

    record_audit_log(actor=None, action="a.one", entity="e.A", entity_id="1")
    record_audit_log(actor=None, action="a.two", entity="e.B", entity_id="2")
    client = APIClient()
    client.force_authenticate(make_user("director"))
    r = client.get("/api/v1/logs/audit/", {"entity": "e.B"})
    assert r.status_code == 200
    assert [row["action"] for row in r.data["results"]] == ["a.two"]
