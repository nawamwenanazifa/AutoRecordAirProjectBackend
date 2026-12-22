"""EgoSMS (Pahappa Comms, Uganda) — the JSON API.

Docs: https://developers.pahappa.com/docs/sending-sms/api-specs-and-usage/

Settings::

    SMS_BACKEND=outbox.sms_backends.egosms.EgoSmsBackend
    EGOSMS_USERNAME=...        API username (Comms > Settings > API Settings),
    EGOSMS_PASSWORD=...        API password  — not your website login
    EGOSMS_SENDER_ID=...       a sender ID set up on your account; empty = EgoSMS
    EGOSMS_PRIORITY=0          0 (most urgent) ... 4 (send later)
    EGOSMS_SANDBOX=False       True sends to the test platform (no real texts)
    EGOSMS_API_URL=            optional override of the endpoint

Request (POST, JSON)::

    {"method": "SendSms",
     "userdata": {"username": "...", "password": "..."},
     "msgdata": [{"number": "256772123456", "message": "...",
                  "senderid": "...", "priority": "0"}]}

Reply, always HTTP 200: ``{"Status": "OK", "Cost": 35, "MsgFollowUpUniqueCode": "..."}``
or ``{"Status": "Failed", "Message": "Wrong Username or Password."}``.
"""
import json
import urllib.request

from django.conf import settings

from outbox.sms_backends import BaseSmsBackend, SendResult

LIVE_URL = "https://comms.egosms.co/api/v1/json/"
SANDBOX_URL = "https://comms-test.pahappa.net/api/v1/json/"


def api_url():
    custom = getattr(settings, "EGOSMS_API_URL", "") or ""
    if custom:
        return custom
    return SANDBOX_URL if getattr(settings, "EGOSMS_SANDBOX", False) else LIVE_URL


class EgoSmsBackend(BaseSmsBackend):
    name = "egosms"

    def send(self, to, body):
        username = getattr(settings, "EGOSMS_USERNAME", "")
        password = getattr(settings, "EGOSMS_PASSWORD", "")
        if not (username and password):
            return SendResult(ok=False, error="EgoSMS is not set up: EGOSMS_USERNAME and EGOSMS_PASSWORD are empty.")
        message = {
            # International form without "+" or "00", e.g. 256772123456.
            "number": to.lstrip("+"),
            "message": body,
            "priority": str(getattr(settings, "EGOSMS_PRIORITY", 0)),
        }
        sender = (getattr(settings, "EGOSMS_SENDER_ID", "") or "").strip()
        if sender:
            message["senderid"] = sender
        payload = {
            "method": "SendSms",
            "userdata": {"username": username, "password": password},
            "msgdata": [message],
        }
        request = urllib.request.Request(
            api_url(),
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        status, text = self.http(request)
        data = self.parse_json(text) or {}
        if status == 200 and str(data.get("Status", "")).upper() == "OK":
            return SendResult(
                ok=True,
                message_id=str(data.get("MsgFollowUpUniqueCode", ""))[:120],
                cost=str(data.get("Cost", ""))[:40],
            )
        reason = data.get("Message") or text[:300] or f"HTTP {status}"
        return SendResult(ok=False, error=f"EgoSMS refused the message: {reason}")
