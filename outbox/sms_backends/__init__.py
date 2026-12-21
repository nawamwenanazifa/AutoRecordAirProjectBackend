"""outbox/sms_backends — pluggable SMS senders.

A backend is a class with ``send(to, body) -> SendResult``. Choose one
with ``settings.SMS_BACKEND`` (a dotted path). Changing provider is one
setting plus, for a new provider, one small class here; nothing else in
the system changes.

    outbox.sms_backends.console.ConsoleSmsBackend   write to the server log (default)
    outbox.sms_backends.egosms.EgoSmsBackend        EgoSMS (Uganda)
    outbox.sms_backends.twilio.TwilioSmsBackend     Twilio
    outbox.sms_backends.locmem.LocMemSmsBackend     in memory (tests)
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from functools import lru_cache

from django.conf import settings
from django.utils.module_loading import import_string

DEFAULT_BACKEND = "outbox.sms_backends.console.ConsoleSmsBackend"


@dataclass
class SendResult:
    ok: bool
    message_id: str = ""
    error: str = ""
    cost: str = ""


class BaseSmsBackend:
    name = "base"
    # False for backends that only pretend (console, memory): the UI says
    # "logged only" so staff do not think the client got a text.
    delivers = True

    def send(self, to: str, body: str) -> SendResult:  # pragma: no cover
        raise NotImplementedError

    @staticmethod
    def timeout():
        return float(getattr(settings, "SMS_TIMEOUT_SECONDS", 15))

    def http(self, request):
        """Open ``request``; return (status, text). Never raises for HTTP errors."""
        try:
            with urllib.request.urlopen(request, timeout=self.timeout()) as resp:  # noqa: S310 — fixed https URL
                return resp.status, resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode("utf-8", "replace")

    @staticmethod
    def parse_json(text):
        try:
            return json.loads(text)
        except (TypeError, ValueError):
            return None


@lru_cache(maxsize=4)
def _load(path):
    return import_string(path)


def get_backend():
    path = getattr(settings, "SMS_BACKEND", "") or DEFAULT_BACKEND
    return _load(path)()


__all__ = ["BaseSmsBackend", "SendResult", "get_backend"]
