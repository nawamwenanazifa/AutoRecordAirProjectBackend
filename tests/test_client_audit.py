"""Everything done to a client is in the audit trail (spec section 11)."""
import pytest
from rest_framework.test import APIClient

from clients.models import Client, ClientStatusChange
from core.models import AuditLog
from tests.helpers import make_invoice, make_user, pay

pytestmark = pytest.mark.django_db

NEW_CLIENT = {
    "client_type": "company", "company_name": "Acme Foods", "phone_number": "+256772123456",
    "email": "info@acme.example.com",
}


def api_for(user):
    api = APIClient()
    api.force_authenticate(user)
    return api


def old_client(**extra):
    """A client from before client changes were audited."""
    return Client.objects.create(
        client_type="company", company_name="Old Client", phone_number="+256772123457", **extra,
    )


def activity(client_id, user=None):
    r = api_for(user or make_user("director")).get(f"/api/v1/clients/{client_id}/activity/")
    assert r.status_code == 200, r.data
    return r.data["results"]


def test_client_changes_are_audited():
    manager = make_user("station_manager")
    api = api_for(manager)

    r = api.post("/api/v1/clients/", NEW_CLIENT)
    assert r.status_code == 201, r.data
    url = f"/api/v1/clients/{r.data['id']}/"
    edit = {"client_category": "prepaid", "phone_number": "+256772999888"}
    assert api.patch(url, edit).status_code == 200
    assert api.patch(url, edit).status_code == 200  # nothing changed: no second entry
    assert api.post(f"{url}suspend/", {"reason": "Overdue"}).status_code == 200
    assert api.post(f"{url}reactivate/").status_code == 200
    assert api.delete(url).status_code == 204

    rows = list(AuditLog.objects.filter(entity="clients.Client", entity_id=r.data["id"]).order_by("created_at"))
    assert [row.action for row in rows] == [
        "client.registered", "client.updated", "client.suspended", "client.reactivated", "client.deleted",
    ]
    assert all(row.actor == manager and row.extra["client"] == "Acme Foods" for row in rows)
    assert rows[1].extra["changed_fields"] == ["client_category", "phone_number"]
    assert rows[1].extra["changes"] == {"client_category": "postpaid -> prepaid"}
    assert "+256772999888" not in str(rows[1].extra)  # contact details stay out of the permanent trail
    assert rows[2].extra["reason"] == "Overdue"


def test_contact_changes_are_audited():
    client = old_client()
    api = api_for(make_user("reception"))

    r = api.post("/api/v1/clients/contacts/", {"client": str(client.pk), "name": "Jane"})
    assert r.status_code == 201, r.data
    url = f"/api/v1/clients/contacts/{r.data['id']}/"
    assert api.patch(url, {"title": "Buyer"}).status_code == 200
    assert api.delete(url).status_code == 204

    assert [row["action"] for row in activity(client.pk)] == [
        "client.contact_removed", "client.contact_updated", "client.contact_added", "client.registered",
    ]


def test_activity_covers_orders_invoices_and_payments_of_this_client_only():
    from products.models import Product

    client, other = old_client(), old_client()
    product = Product.objects.create(name="Jingle", category="advert", default_price="1000.00")
    r = api_for(make_user("reception")).post("/api/v1/products/enrollments/", {
        "client": str(client.pk), "product": str(product.pk), "quantity": 1,
        "booking_start": "2030-01-01", "booking_end": "2030-01-02", "times": ["10:00"],
    }, format="json")
    assert r.status_code == 201, r.data
    assert api_for(make_user("accountant")).post(
        f"/api/v1/products/enrollments/{r.data['id']}/confirm/"
    ).status_code == 200
    finance = make_user("finance"), make_user("accountant")
    pay(make_invoice(client), "100.00", recorder=finance[0], confirmer=finance[1])
    pay(make_invoice(other), "100.00", recorder=finance[0], confirmer=finance[1])

    assert sorted(row["action"] for row in activity(client.pk)) == [
        "client.registered", "enrollment.confirmed", "enrollment.created", "payment.confirmed", "payment.recorded",
    ]


def test_activity_shows_what_happened_before_clients_were_audited():
    reception, manager = make_user("reception"), make_user("station_manager")
    client = old_client(created_by=reception)
    ClientStatusChange.objects.create(
        client=client, previous_status="active", new_status="suspended", reason="Old reason", changed_by=manager,
    )
    api_for(manager).post(f"/api/v1/clients/{client.pk}/blacklist/", {"reason": "New reason"})

    rows = activity(client.pk)

    assert [row["action"] for row in rows] == ["client.blacklisted", "client.suspended", "client.registered"]
    assert rows[1]["extra"]["reason"] == "Old reason" and rows[1]["actor_repr"] == str(manager)
    assert rows[2]["actor_repr"] == str(reception)
    assert AuditLog.objects.filter(entity="clients.Client").count() == 1  # reading writes nothing


def test_activity_needs_audit_access():
    client = old_client()
    assert api_for(make_user("reception")).get(f"/api/v1/clients/{client.pk}/activity/").status_code == 403


def test_audit_trail_finds_clients_by_entity_word_and_by_name():
    api_for(make_user("reception")).post("/api/v1/clients/", NEW_CLIENT)
    director = api_for(make_user("director"))
    for params in ({"entity": "client"}, {"search": "acme"}):
        r = director.get("/api/v1/logs/audit/", params)
        assert [row["action"] for row in r.data["results"]] == ["client.registered"], params
