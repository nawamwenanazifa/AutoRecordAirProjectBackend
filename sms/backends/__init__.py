"""sms/backends — pluggable senders.

A backend is a class with ``send(to, body) -> SendResult``. Pick one with
``settings.SMS_BACKEND`` (a dotted path). Swapping provider is one
setting plus one small class: nothing else in the system changes.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from django.conf import settings
from django.utils.module_loading import import_string

DEFAULT_BACKEND = "sms.backends.console.ConsoleSmsBackend"


@dataclass
class SendResult:
    ok: bool
    message_id: str = ""
    error: str = ""


class BaseSmsBackend:
    name = "base"

    def send(self, to: str, body: str) -> SendResult:  # pragma: no cover
        raise NotImplementedError


@lru_cache(maxsize=4)
def _load(path):
    return import_string(path)


def get_backend():
    path = getattr(settings, "SMS_BACKEND", "") or DEFAULT_BACKEND
    return _load(path)()


__all__ = ["BaseSmsBackend", "SendResult", "get_backend"]
