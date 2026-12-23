"""Emails and SMS go out the moment things happen, and failures are retried."""
from datetime import timedelta
from unittest import mock

import pytest
from django.core import mail
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from clients.tests.factories import ClientFactory
from notifications.constants import NotificationPriority
from notifications.services import notify_user
from outbox.constants import Channel, Purpose, Status
from outbox.models import OutboundMessage
from outbox.services import queue_email, queue_sms, retry_pending
from outbox.sms_backends import SendResult
from tests.helpers import make_invoice, make_user

pytestmark = pytest.mark.django_db

PAYMENTS = "/api/v1/finance/payments/"
INVOICES = "/api/v1/finance/invoices/"


@pytest.fixture(autouse=True)
def _commit_now(request):
    """Tests run inside one transaction that never commits, so run the
    after-commit send straight away (except where a test checks rollback)."""
    if request.node.get_closest_marker("real_on_commit"):
        yield
        return
    with mock.patch("outbox.services.transaction.on_commit", lambda fn, *a, **k: fn()):
        yield


def _api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def _record_cash(user, invoice, amount="40000"):
    return _api(user).post(PAYMENTS + "record/", {
        "invoice": str(invoice.pk), "amount": amount, "method": "cash",
        "received_at": timezone.now().isoformat(),
    }, format="json")


# --- clients ----------------------------------------------------------------------

def test_cash_payment_texts_and_emails_the_client_at_once(_outbox_in_memory):
    client = ClientFactory(phone_number="0772123456", email="amina@busogaone.com")
    invoice = make_invoice(client, amount="100000.00")
    r = _record_cash(make_user("reception"), invoice)
    assert r.status_code == 201, r.data

    assert len(_outbox_in_memory) == 1
    sms = _outbox_in_memory[0]
    assert sms["to"] == "+256772123456"
    assert "UGX 40,000" in sms["body"] and "Balance due: UGX 60,000" in sms["body"]

    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["amina@busogaone.com"]
    assert invoice.reference_number in mail.outbox[0].subject

    assert r.data["client_messages"]["sms"]["status"] == Status.SENT
    assert r.data["client_messages"]["email"]["status"] == Status.SENT


def test_client_without_email_still_gets_sms(_outbox_in_memory):
    invoice = make_invoice(ClientFactory(email=""))
    _record_cash(make_user("reception"), invoice)
    assert len(_outbox_in_memory) == 1
    assert len(mail.outbox) == 0


def test_confirming_sends_the_receipt_number(_outbox_in_memory):
    invoice = make_invoice(ClientFactory(email="client@busogaone.com"))
    r = _record_cash(make_user("reception"), invoice)
    _outbox_in_memory.clear()
    mail.outbox.clear()
    r = _api(make_user("accountant")).post(PAYMENTS + f"{r.data['id']}/confirm/")
    assert r.status_code == 200, r.data
    assert len(_outbox_in_memory) == 1 and r.data["receipt_number"] in _outbox_in_memory[0]["body"]
    assert len(mail.outbox) == 1 and r.data["receipt_number"] in mail.outbox[0].subject


def test_issuing_an_invoice_messages_the_client(_outbox_in_memory):
    client = ClientFactory()
    today = timezone.localdate()
    r = _api(make_user("accountant")).post(INVOICES + "issue/", {
        "client": str(client.pk), "category": "advertisement", "amount": "250000",
        "period_start": str(today), "period_end": str(today + timedelta(days=7)),
    }, format="json")
    assert r.status_code == 201, r.data
    assert any("UGX 250,000" in m["body"] for m in _outbox_in_memory)


def test_send_again_from_invoice_and_payment(_outbox_in_memory):
    invoice = make_invoice(ClientFactory())
    r = _record_cash(make_user("reception"), invoice)
    _outbox_in_memory.clear()
    reception = make_user("reception")
    assert _api(reception).post(PAYMENTS + f"{r.data['id']}/send_messages/").status_code == 200
    assert _api(reception).post(INVOICES + f"{invoice.pk}/send_messages/").status_code == 200
    assert len(_outbox_in_memory) == 2
    assert _api(make_user("presenter")).post(INVOICES + f"{invoice.pk}/send_messages/").status_code == 403


@pytest.mark.real_on_commit
def test_rolled_back_action_sends_nothing(_outbox_in_memory, django_capture_on_commit_callbacks):
    from django.db import transaction

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        with pytest.raises(RuntimeError):
            with transaction.atomic():
                queue_sms(phone="0772123456", body="hello", purpose=Purpose.OTHER)
                raise RuntimeError
    assert callbacks == []
    assert _outbox_in_memory == []
    assert not OutboundMessage.objects.exists()


@pytest.mark.real_on_commit
def test_message_goes_out_when_the_action_commits(_outbox_in_memory, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        queue_sms(phone="0772123456", body="hello", purpose=Purpose.OTHER)
        assert _outbox_in_memory == []
    assert len(_outbox_in_memory) == 1


def test_landline_and_missing_number_are_logged_not_sent(_outbox_in_memory):
    a = queue_sms(phone="0414123456", body="x")
    b = queue_sms(phone="", body="x")
    c = queue_email(address="", subject="s", body="x")
    assert (a.status, b.status, c.status) == (Status.SKIPPED,) * 3
    assert "landline" in a.error
    assert _outbox_in_memory == []


def test_sms_off_switch(settings, _outbox_in_memory):
    settings.SMS_ENABLED = False
    msg = queue_sms(phone="0772123456", body="x")
    assert msg.status == Status.SKIPPED and _outbox_in_memory == []


# --- staff --------------------------------------------------------------------------

def test_staff_notification_is_emailed_and_texted(_outbox_in_memory):
    user = make_user("accountant", phone_number="+256782123456")
    notify_user(recipient=user, title="Payment authorized", message="Pay REQ-1.",
                link="/requisitions/1", priority=NotificationPriority.HIGH)
    assert len(mail.outbox) == 1 and "Payment authorized" in mail.outbox[0].subject
    assert "/requisitions/1" in mail.outbox[0].body
    assert len(_outbox_in_memory) == 1 and _outbox_in_memory[0]["to"] == "+256782123456"


def test_low_priority_is_not_texted(_outbox_in_memory):
    user = make_user("accountant", phone_number="+256782123456")
    notify_user(recipient=user, title="FYI", priority=NotificationPriority.LOW)
    assert _outbox_in_memory == []
    assert len(mail.outbox) == 1


def test_in_app_only_notification(_outbox_in_memory):
    user = make_user("accountant", phone_number="+256782123456")
    notify_user(recipient=user, title="Closed", email=False)
    assert _outbox_in_memory == [] and mail.outbox == []


# --- failures and retries ---------------------------------------------------------

def test_failed_sms_is_retried_until_it_goes(settings):
    settings.OUTBOX_MAX_ATTEMPTS = 3
    flaky = mock.Mock(side_effect=[
        SendResult(ok=False, error="network down"),
        SendResult(ok=True, message_id="abc"),
    ])
    with mock.patch("outbox.sms_backends.locmem.LocMemSmsBackend.send", flaky):
        msg = queue_sms(phone="0772123456", body="x")
        msg.refresh_from_db()
        assert msg.status == Status.FAILED and msg.attempts == 1 and "network down" in msg.error
        # Too soon for the next try.
        assert retry_pending() == []
        OutboundMessage.objects.filter(pk=msg.pk).update(last_attempt_at=timezone.now() - timedelta(minutes=5))
        call_command("send_pending_messages")
    msg.refresh_from_db()
    assert msg.status == Status.SENT and msg.attempts == 2 and msg.provider_message_id == "abc"


def test_retries_stop_at_the_limit(settings):
    settings.OUTBOX_MAX_ATTEMPTS = 1
    with mock.patch("outbox.sms_backends.locmem.LocMemSmsBackend.send",
                    return_value=SendResult(ok=False, error="no credit")):
        msg = queue_sms(phone="0772123456", body="x")
        OutboundMessage.objects.filter(pk=msg.pk).update(last_attempt_at=timezone.now() - timedelta(hours=2))
        assert retry_pending() == []
    msg.refresh_from_db()
    assert msg.attempts == 1 and msg.status == Status.FAILED


def test_crashing_provider_never_breaks_the_payment(_outbox_in_memory):
    invoice = make_invoice(ClientFactory())
    with mock.patch("outbox.sms_backends.locmem.LocMemSmsBackend.send", side_effect=RuntimeError("boom")):
        r = _record_cash(make_user("reception"), invoice)
    assert r.status_code == 201
    msg = OutboundMessage.objects.get(channel=Channel.SMS)
    assert msg.status == Status.FAILED and "boom" in msg.error


# --- providers -----------------------------------------------------------------------

class _Resp:
    def __init__(self, status, text):
        self.status, self._text = status, text

    def read(self):
        return self._text.encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_egosms_backend(settings):
    import json

    from outbox.sms_backends.egosms import EgoSmsBackend

    settings.EGOSMS_USERNAME, settings.EGOSMS_PASSWORD, settings.EGOSMS_SENDER_ID = "u", "p", "BusogaOneFM"
    with mock.patch("urllib.request.urlopen",
                    return_value=_Resp(200, '{"Status":"OK","Cost":"35","MsgFollowUpUniqueCode":"Api123"}')) as op:
        result = EgoSmsBackend().send("+256772123456", "Hello")
    req = op.call_args[0][0]
    assert req.full_url == "https://comms.egosms.co/api/v1/json/"
    sent = json.loads(req.data)
    assert sent["method"] == "SendSms" and sent["userdata"] == {"username": "u", "password": "p"}
    assert sent["msgdata"][0] == {"number": "256772123456", "message": "Hello", "senderid": "BusogaOneFM",
                                  "priority": "0"}
    assert result.ok and result.message_id == "Api123" and result.cost == "35"

    with mock.patch("urllib.request.urlopen",
                    return_value=_Resp(200, '{"Status":"Failed","Message":"Wrong Username or Password"}')):
        result = EgoSmsBackend().send("+256772123456", "Hello")
    assert not result.ok and "Wrong Username" in result.error


def test_egosms_needs_credentials(settings):
    from outbox.sms_backends.egosms import EgoSmsBackend

    settings.EGOSMS_USERNAME = ""
    assert not EgoSmsBackend().send("+256772123456", "x").ok


def test_twilio_backend(settings):
    from urllib.parse import parse_qs

    from outbox.sms_backends.twilio import TwilioSmsBackend

    settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN, settings.TWILIO_FROM = "AC1", "tok", "+15005550006"
    with mock.patch("urllib.request.urlopen",
                    return_value=_Resp(201, '{"sid":"SM1","status":"queued","price":null}')) as op:
        result = TwilioSmsBackend().send("+256772123456", "Hello")
    req = op.call_args[0][0]
    assert "/Accounts/AC1/Messages.json" in req.full_url
    assert parse_qs(req.data.decode())["To"] == ["+256772123456"]
    assert result.ok and result.message_id == "SM1"


# --- message log ---------------------------------------------------------------------

def test_message_log_for_admins_only():
    queue_sms(phone="0772123456", body="x")
    r = _api(make_user("director")).get("/api/v1/outbox/messages/?channel=sms")
    assert r.status_code == 200 and r.data["count"] == 1 if isinstance(r.data, dict) else len(r.data) == 1
    assert _api(make_user("reception")).get("/api/v1/outbox/messages/").status_code == 403
    s = _api(make_user("director")).get("/api/v1/outbox/messages/status/")
    assert s.status_code == 200 and s.data["sms_provider"] == "locmem"


def test_resend_from_log(_outbox_in_memory):
    msg = queue_sms(phone="0772123456", body="x")
    r = _api(make_user("director")).post(f"/api/v1/outbox/messages/{msg.pk}/resend/")
    assert r.status_code == 201
    assert len(_outbox_in_memory) == 2


def test_payment_list_shows_each_payments_messages(_outbox_in_memory):
    invoice = make_invoice(ClientFactory())
    _record_cash(make_user("reception"), invoice, "10000")
    _record_cash(make_user("reception"), invoice, "20000")
    r = _api(make_user("accountant")).get(PAYMENTS + f"?invoice={invoice.pk}")
    rows = r.data["results"] if isinstance(r.data, dict) else r.data
    assert len(rows) == 2
    assert all(row["client_messages"]["sms"]["status"] == Status.SENT for row in rows)


def test_front_desk_sees_payments_on_an_invoice_but_not_all_payments(_outbox_in_memory):
    invoice = make_invoice(ClientFactory())
    reception = make_user("reception")
    _record_cash(reception, invoice)
    assert _api(reception).get(PAYMENTS + f"?invoice={invoice.pk}").status_code == 200
    assert _api(reception).get(PAYMENTS).status_code == 403


def test_egosms_sandbox_and_default_sender(settings):
    import json

    from outbox.sms_backends.egosms import EgoSmsBackend

    settings.EGOSMS_USERNAME, settings.EGOSMS_PASSWORD, settings.EGOSMS_SENDER_ID = "u", "p", ""
    settings.EGOSMS_SANDBOX = True
    with mock.patch("urllib.request.urlopen",
                    return_value=_Resp(200, '{"Status":"OK","Cost":0.09,"MsgFollowUpUniqueCode":"x"}')) as op:
        result = EgoSmsBackend().send("+256772123456", "Hi")
    req = op.call_args[0][0]
    assert req.full_url == "https://comms-test.pahappa.net/api/v1/json/"
    assert "senderid" not in json.loads(req.data)["msgdata"][0]
    assert result.ok and result.cost == "0.09"


def test_send_test_sms_command(settings, _outbox_in_memory):
    from io import StringIO

    from django.core.management.base import CommandError

    out = StringIO()
    call_command("send_test_sms", "0772 123456", stdout=out)
    assert "Accepted" in out.getvalue() and _outbox_in_memory[0]["to"] == "+256772123456"
    with pytest.raises(CommandError):
        call_command("send_test_sms", "0414123456")
