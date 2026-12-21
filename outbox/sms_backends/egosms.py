"""EgoSMS (Pahappa, Uganda) — the JSON API.

Settings::

    SMS_BACKEND=outbox.sms_backends.egosms.EgoSmsBackend
    EGOSMS_USERNAME=...        your EgoSMS login
    EGOSMS_PASSWORD=...        your EgoSMS password
    EGOSMS_SENDER_ID=...       up to 11 characters, e.g. BusogaOne
    EGOSMS_API_URL=            optional; defaults to the live JSON endpoint

Request::

    {"method": "SendSms",
     "userdata": {"username": "...", "password": "..."},
     "msgdata": [{"number": "256772123456", "message": "...", "senderid": "..."}]}

Reply: ``{"Status": "OK", "Cost": "35", "MsgFollowUpUniqueCode": "..."}``
or ``{"Status": "Failed", "Message": "..."}``.
"""
import json
import urllib.request

from django.conf import settings

from outbox.sms_backends import BaseSmsBackend, SendResult

LIVE_URL = "https://www.egosms.co/api/v1/json/"


class EgoSmsBackend(BaseSmsBackend):
    name = "egosms"

    def send(self, to, body):
        username = getattr(settings, "EGOSMS_USERNAME", "")
        password = getattr(settings, "EGOSMS_PASSWORD", "")
        if not (username and password):
            return SendResult(ok=False, error="EgoSMS is not set up: EGOSMS_USERNAME and EGOSMS_PASSWORD are empty.")
        payload = {
            "method": "SendSms",
            "userdata": {"username": username, "password": password},
            "msgdata": [{
                "number": to.lstrip("+"),
                "message": body,
                "senderid": (getattr(settings, "EGOSMS_SENDER_ID", "") or "")[:11],
            }],
        }
        request = urllib.request.Request(
            getattr(settings, "EGOSMS_API_URL", "") or LIVE_URL,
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
