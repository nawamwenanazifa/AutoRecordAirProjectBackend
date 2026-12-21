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


@pytest.mark.django_db
def test_audit_export_is_csv_filtered_safe_and_audited():
    import csv
    import io

    from rest_framework.test import APIClient

    record_audit_log(actor=None, action="a.one", entity="e.A", entity_id="1", extra={"note": "=HYPERLINK(1)"})
    record_audit_log(actor=None, action="a.two", entity="e.B", entity_id="2")
    director = make_user("director")
    client = APIClient()
    client.force_authenticate(director)

    r = client.get("/api/v1/logs/audit/export/", {"entity": "e.A"})

    assert r.status_code == 200
    assert r["Content-Type"].startswith("text/csv")
    assert "attachment" in r["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"))))
    assert rows[0][:4] == ["When", "Who", "Role", "Action"]
    assert [row[3] for row in rows[1:]] == ["a.one"]
    assert not rows[1][6].startswith("=")  # details are JSON, never a formula
    exported = AuditLog.objects.get(action="audit_log.exported")
    assert exported.actor == director and exported.extra["rows"] == 1
    assert exported.extra["filters"] == {"entity": "e.A"}


@pytest.mark.django_db
def test_audit_export_needs_audit_access():
    from rest_framework.test import APIClient

    client = APIClient()
    client.force_authenticate(make_user("presenter"))
    assert client.get("/api/v1/logs/audit/export/").status_code == 403


def test_csv_cells_cannot_start_a_formula():
    from logs.api.views import _csv_safe

    assert _csv_safe("=SUM(A1)") == "'=SUM(A1)"
    assert _csv_safe("-2+3") == "'-2+3"
    assert _csv_safe("Director") == "Director"
    assert _csv_safe(None) == ""
