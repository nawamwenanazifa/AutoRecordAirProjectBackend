"""Keeps messages in memory. For tests: inspect ``outbox``."""
import uuid

from outbox.sms_backends import BaseSmsBackend, SendResult

outbox = []


class LocMemSmsBackend(BaseSmsBackend):
    name = "locmem"
    delivers = False

    def send(self, to, body):
        outbox.append({"to": to, "body": body})
        return SendResult(ok=True, message_id=f"locmem-{uuid.uuid4().hex[:12]}")
