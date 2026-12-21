"""Writes messages to the server log instead of sending them."""
import logging
import uuid

from outbox.sms_backends import BaseSmsBackend, SendResult

logger = logging.getLogger("outbox")


class ConsoleSmsBackend(BaseSmsBackend):
    name = "console"
    delivers = False

    def send(self, to, body):
        logger.info("SMS (not sent, console backend) to %s: %s", to, body)
        return SendResult(ok=True, message_id=f"console-{uuid.uuid4().hex[:12]}")
