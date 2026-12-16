"""Writes messages to the server log instead of sending them.

The default until a provider is configured, and handy in development.
"""
import logging
import uuid

from sms.backends import BaseSmsBackend, SendResult

logger = logging.getLogger("sms")


class ConsoleSmsBackend(BaseSmsBackend):
    name = "console"

    def send(self, to, body):
        logger.info("SMS to %s: %s", to, body)
        return SendResult(ok=True, message_id=f"console-{uuid.uuid4().hex[:12]}")
