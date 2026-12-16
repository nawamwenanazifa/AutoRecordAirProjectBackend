"""Client SMS: proof of payment, receipts, invoices, and the cash-only desk."""
from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from clients.tests.factories import ClientFactory
from sms.backends import SendResult
from sms.backends.africastalking import parse_response
from sms.backends.locmem import outbox
from sms.constants import SmsPurpose, SmsStatus
from sms.models import SmsMessage
from sms.phone import normalize_phone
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


# --- phone numbers -------------------------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("0772123456", "+256772123456"),
    ("0772 123 456", "+256772123456"),
    ("+256772123456", "+256772123456"),
    ("256772123456", "+256772123456"),
    ("772123456", "+256772123456"),
    ("00256772123456", "+256772123456"),
    ("", ""),
    ("12", ""),
])
def test_normalize_phone(raw, expected):
    assert normalize_phone(raw) == expected


# --- cash desk ---------------------------------------------------------------------

def test_reception_records_cash_and_client_gets_sms_at_once(django_capture_on_commit_callbacks):
    client = ClientFactory(phone_number="0772123456")
    invoice = make_invoice(client, amount="100000.00")
    with django_capture_on_commit_callbacks(execute=True):
        r = _api(make_user("reception")).post(PAYMENTS + "record/", _pay_body(invoice), format="json")
    assert r.status_code == 201, r.data
    assert len(outbox) == 1
    assert outbox[0]["to"] == "+256772123456"
    body = outbox[0]["body"]
    assert "40,000" in body and invoice.reference_number in body and "60,000" in body
    sms = SmsMessage.objects.get()
    assert sms.status == SmsStatus.SENT and sms.purpose == SmsPurpose.PAYMENT_RECEIVED
    assert sms.entity_id == str(r.data["id"])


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


def test_reception_cannot_issue_invoices_but_accountant_can(django_capture_on_commit_callbacks):
    client = ClientFactory(phone_number="+256701000001")
    today = timezone.localdate()
    body = {"client": str(client.pk), "category": "advertisement", "amount": "250000",
            "period_start": str(today), "period_end": str(today + timedelta(days=7)),
            "due_at": str(today + timedelta(days=7))}
    assert _api(make_user("reception")).post(INVOICES + "issue/", body, format="json").status_code == 403
    with django_capture_on_commit_callbacks(execute=True):
        r = _api(make_user("accountant")).post(INVOICES + "issue/", body, format="json")
    assert r.status_code == 201, r.data
    assert len(outbox) == 1 and r.data["reference_number"] in outbox[0]["body"]
    assert "250,000" in outbox[0]["body"]


def test_reception_still_sees_invoices_to_take_cash():
    make_invoice(ClientFactory())
    assert _api(make_user("reception")).get(INVOICES).status_code == 200


def test_confirmation_texts_the_receipt_number(django_capture_on_commit_callbacks):
    invoice = make_invoice(ClientFactory(), amount="50000.00")
    with django_capture_on_commit_callbacks(execute=True):
        p = _api(make_user("reception")).post(PAYMENTS + "record/", _pay_body(invoice, amount="50000"), format="json")
        r = _api(make_user("accountant")).post(f"{PAYMENTS}{p.data['id']}/confirm/")
    assert r.status_code == 200, r.data
    assert len(outbox) == 2
    assert r.data["receipt_number"] in outbox[1]["body"]
    assert r.data["sms"]["purpose"] == SmsPurpose.PAYMENT_RECEIPT


def test_rolled_back_payment_sends_nothing():
    """No commit, no SMS: callbacks are not executed here."""
    invoice = make_invoice(ClientFactory())
    _api(make_user("reception")).post(PAYMENTS + "record/", _pay_body(invoice), format="json")
    assert outbox == []


# --- failures and retries ----------------------------------------------------------

def test_missing_phone_is_recorded_as_not_sent(django_capture_on_commit_callbacks):
    client = ClientFactory()
    client.phone_number = ""
    client.save(update_fields=["phone_number"])
    invoice = make_invoice(client)
    with django_capture_on_commit_callbacks(execute=True):
        r = _api(make_user("reception")).post(PAYMENTS + "record/", _pay_body(invoice), format="json")
    assert r.status_code == 201
    assert outbox == []
    sms = SmsMessage.objects.get()
    assert sms.status == SmsStatus.SKIPPED and "phone" in sms.error


def test_provider_failure_never_breaks_the_payment_and_is_retried(
    django_capture_on_commit_callbacks, monkeypatch,
):
    from sms.backends.locmem import LocMemSmsBackend
    from sms.services import retry_pending

    monkeypatch.setattr(LocMemSmsBackend, "send", lambda self, to, body: SendResult(ok=False, error="down"))
    invoice = make_invoice(ClientFactory())
    with django_capture_on_commit_callbacks(execute=True):
        r = _api(make_user("reception")).post(PAYMENTS + "record/", _pay_body(invoice), format="json")
    assert r.status_code == 201
    sms = SmsMessage.objects.get()
    assert sms.status == SmsStatus.FAILED and sms.attempts == 1

    monkeypatch.undo()
    retry_pending()
    sms.refresh_from_db()
    assert sms.status == SmsStatus.SENT and sms.attempts == 2


def test_resend_payment_and_invoice_sms(django_capture_on_commit_callbacks):
    invoice = make_invoice(ClientFactory(), amount="90000.00")
    reception = make_user("reception")
    with django_capture_on_commit_callbacks(execute=True):
        p = _api(reception).post(PAYMENTS + "record/", _pay_body(invoice), format="json")
        assert _api(reception).post(f"{PAYMENTS}{p.data['id']}/send_sms/").status_code == 200
        r = _api(make_user("accountant")).post(f"{INVOICES}{invoice.pk}/send_sms/")
    assert r.status_code == 200, r.data
    assert len(outbox) == 3
    assert _api(make_user("presenter")).post(f"{INVOICES}{invoice.pk}/send_sms/").status_code == 403


def test_africastalking_response_parsing():
    ok = parse_response({"SMSMessageData": {"Message": "Sent to 1/1", "Recipients": [
        {"statusCode": 101, "number": "+256772123456", "status": "Success", "messageId": "ATPid_1"}]}})
    assert ok.ok and ok.message_id == "ATPid_1"
    bad = parse_response({"SMSMessageData": {"Recipients": [{"statusCode": 403, "status": "InvalidPhoneNumber"}]}})
    assert not bad.ok and "InvalidPhoneNumber" in bad.error
    assert not parse_response({"SMSMessageData": {"Message": "InvalidSenderId", "Recipients": []}}).ok


# --- dashboard reminder ------------------------------------------------------------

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
