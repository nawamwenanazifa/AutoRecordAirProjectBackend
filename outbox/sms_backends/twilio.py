"""Twilio — the Programmable Messaging REST API.

Settings::

    SMS_BACKEND=outbox.sms_backends.twilio.TwilioSmsBackend
    TWILIO_ACCOUNT_SID=AC...
    TWILIO_AUTH_TOKEN=...
    TWILIO_FROM=+1...          a Twilio number or an alphanumeric sender ID
    TWILIO_MESSAGING_SERVICE_SID=MG...   optional; used instead of TWILIO_FROM
"""
import base64
import urllib.parse
import urllib.request

from django.conf import settings

from outbox.sms_backends import BaseSmsBackend, SendResult

API = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"


class TwilioSmsBackend(BaseSmsBackend):
    name = "twilio"

    def send(self, to, body):
        sid = getattr(settings, "TWILIO_ACCOUNT_SID", "")
        token = getattr(settings, "TWILIO_AUTH_TOKEN", "")
        service = getattr(settings, "TWILIO_MESSAGING_SERVICE_SID", "")
        sender = getattr(settings, "TWILIO_FROM", "")
        if not (sid and token and (service or sender)):
            return SendResult(
                ok=False,
                error="Twilio is not set up: TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN and TWILIO_FROM are needed.",
            )
        fields = {"To": to, "Body": body}
        if service:
            fields["MessagingServiceSid"] = service
        else:
            fields["From"] = sender
        auth = base64.b64encode(f"{sid}:{token}".encode()).decode()
        request = urllib.request.Request(
            API.format(sid=urllib.parse.quote(sid)),
            data=urllib.parse.urlencode(fields).encode("utf-8"),
            headers={"Authorization": f"Basic {auth}", "Accept": "application/json"},
            method="POST",
        )
        status, text = self.http(request)
        data = self.parse_json(text) or {}
        if status in (200, 201) and data.get("sid") and data.get("status") not in ("failed", "undelivered"):
            return SendResult(ok=True, message_id=str(data["sid"]), cost=str(data.get("price") or ""))
        reason = data.get("message") or text[:300] or f"HTTP {status}"
        return SendResult(ok=False, error=f"Twilio refused the message: {reason}")
