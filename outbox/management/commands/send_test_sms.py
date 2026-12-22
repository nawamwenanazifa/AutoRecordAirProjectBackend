"""Send one text right now, to check the SMS provider is set up.

    python manage.py send_test_sms 0772123456
    python manage.py send_test_sms 0772123456 --message "Hello from AutoRecords Air"

Sends directly through SMS_BACKEND (not the outbox), and prints exactly
what the provider answered.
"""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core.validators.contacts import is_mobile, normalize_phone
from outbox.sms_backends import get_backend


class Command(BaseCommand):
    help = "Send one test SMS through the configured provider and show the result."

    def add_arguments(self, parser):
        parser.add_argument("number")
        parser.add_argument("--message", default="")

    def handle(self, *args, number, message, **options):
        to = normalize_phone(number)
        if not to:
            raise CommandError(f"{number!r} is not a real phone number.")
        if not is_mobile(to):
            raise CommandError(f"{to} is a landline and cannot receive SMS.")
        backend = get_backend()
        station = getattr(settings, "SMS_STATION_NAME", "") or getattr(settings, "STATION_NAME", "")
        body = message or f"{station}: test message from AutoRecords Air. SMS is working."
        self.stdout.write(f"Provider: {getattr(backend, 'name', type(backend).__name__)}")
        if backend.name == "egosms":
            from outbox.sms_backends.egosms import api_url
            self.stdout.write(f"Endpoint: {api_url()}")
        self.stdout.write(f"Sending to {to}: {body}")
        result = backend.send(to, body)
        if not getattr(backend, "delivers", True):
            self.stdout.write(self.style.WARNING(
                "This backend only writes to the log; no real text was sent. Set SMS_BACKEND in .env."))
        if result.ok:
            self.stdout.write(self.style.SUCCESS(
                f"Accepted. Reference: {result.message_id or '-'}  Cost: {result.cost or '-'}"))
        else:
            raise CommandError(result.error)
