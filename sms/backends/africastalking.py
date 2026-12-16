"""Africa's Talking bulk SMS (covers MTN and Airtel Uganda).

Settings (from .env):
    AFRICASTALKING_USERNAME   your app username ("sandbox" for the sandbox)
    AFRICASTALKING_API_KEY    the API key for that app
    AFRICASTALKING_SENDER_ID  optional registered sender ID / short code
    AFRICASTALKING_SANDBOX    True to use the sandbox API

Uses only the standard library, so no extra package is needed.
API: POST {base}/version1/messaging, form-encoded, header ``apiKey``.
A recipient with statusCode 100, 101 or 102 was accepted.
"""
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings

from sms.backends import BaseSmsBackend, SendResult

logger = logging.getLogger("sms")

LIVE_URL = "https://api.africastalking.com/version1/messaging"
SANDBOX_URL = "https://api.sandbox.africastalking.com/version1/messaging"
ACCEPTED_CODES = {100, 101, 102}
TIMEOUT_SECONDS = 15


class AfricasTalkingSmsBackend(BaseSmsBackend):
    name = "africastalking"

    def __init__(self):
        self.username = getattr(settings, "AFRICASTALKING_USERNAME", "")
        self.api_key = getattr(settings, "AFRICASTALKING_API_KEY", "")
        self.sender_id = getattr(settings, "AFRICASTALKING_SENDER_ID", "")
        self.url = SANDBOX_URL if getattr(settings, "AFRICASTALKING_SANDBOX", False) else LIVE_URL

    def send(self, to, body):
        if not (self.username and self.api_key):
            return SendResult(ok=False, error="Africa's Talking username or API key is not set.")

        form = {"username": self.username, "to": to, "message": body}
        if self.sender_id:
            form["from"] = self.sender_id
        request = urllib.request.Request(
            self.url,
            data=urllib.parse.urlencode(form).encode(),
            headers={
                "apiKey": self.api_key,
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                payload = json.loads(response.read().decode() or "{}")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:300]
            return SendResult(ok=False, error=f"HTTP {exc.code}: {detail}")
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            return SendResult(ok=False, error=f"{type(exc).__name__}: {exc}")

        return parse_response(payload)


def parse_response(payload):
    data = (payload or {}).get("SMSMessageData") or {}
    recipients = data.get("Recipients") or []
    if not recipients:
        return SendResult(ok=False, error=str(data.get("Message") or "No recipient in response.")[:300])
    first = recipients[0]
    try:
        code = int(first.get("statusCode"))
    except (TypeError, ValueError):
        code = None
    if code in ACCEPTED_CODES:
        return SendResult(ok=True, message_id=str(first.get("messageId", "")))
    return SendResult(ok=False, error=f"{first.get('status', 'Rejected')} (code {code})")
