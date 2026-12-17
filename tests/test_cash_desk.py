"""Front desk takes cash only; invoices are the accountant's; invoicing reminders."""
from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from clients.tests.factories import ClientFactory
from tests.helpers import make_invoice, make_user

pytestmark = pytest.mark.django_db

PAYMENTS = "/api/v1/finance/payments/"
INVOICES = "/api/v1/finance/invoices/"


def _api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def _pay_body(invoice, method="cash", amount="40000"):
    return {"invoice": str(invoice.pk), "amount": amount, "method": method,
            "received_at": timezone.now().isoformat()}


def test_reception_records_cash():
    invoice = make_invoice(ClientFactory(), amount="100000.00")
    r = _api(make_user("reception")).post(PAYMENTS + "record/", _pay_body(invoice), format="json")
    assert r.status_code == 201, r.data


@pytest.mark.parametrize("method", ["mobile_money", "bank_transfer", "cheque"])
def test_reception_cannot_record_non_cash(method):
    invoice = make_invoice(ClientFactory())
    r = _api(make_user("reception")).post(PAYMENTS + "record/", _pay_body(invoice, method), format="json")
    assert r.status_code == 403
    assert not invoice.payments.exists()


def test_accountant_records_any_method():
    invoice = make_invoice(ClientFactory())
    r = _api(make_user("accountant")).post(PAYMENTS + "record/", _pay_body(invoice, "mobile_money"), format="json")
    assert r.status_code == 201, r.data


def test_reception_cannot_issue_invoices_but_accountant_can():
    client = ClientFactory()
    today = timezone.localdate()
    body = {"client": str(client.pk), "category": "advertisement", "amount": "250000",
            "period_start": str(today), "period_end": str(today + timedelta(days=7))}
    assert _api(make_user("reception")).post(INVOICES + "issue/", body, format="json").status_code == 403
    assert _api(make_user("accountant")).post(INVOICES + "issue/", body, format="json").status_code == 201


def test_reception_still_sees_invoices_to_take_cash():
    make_invoice(ClientFactory())
    assert _api(make_user("reception")).get(INVOICES).status_code == 200


def test_invoicing_reminders_for_the_accountant():
    client = ClientFactory()
    today = timezone.localdate()
    overdue = make_invoice(client)
    overdue.due_at = today - timedelta(days=2)
    overdue.save(update_fields=["due_at"])
    soon = make_invoice(client)
    soon.due_at = today + timedelta(days=1)
    soon.save(update_fields=["due_at"])

    r = _api(make_user("accountant")).get(INVOICES + "reminders/")
    assert r.status_code == 200, r.data
    assert r.data["overdue"]["count"] == 1
    assert r.data["overdue"]["items"][0]["reference_number"] == overdue.reference_number
    assert r.data["due_soon"]["count"] == 1
    assert "orders_to_invoice" in r.data
    assert _api(make_user("reception")).get(INVOICES + "reminders/").status_code == 403
