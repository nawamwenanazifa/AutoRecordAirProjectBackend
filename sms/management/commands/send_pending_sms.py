"""Retry client SMS that are queued or failed. Run from cron, e.g. every 5 minutes:

    */5 * * * *  cd /srv/backend && python manage.py send_pending_sms
"""
from django.core.management.base import BaseCommand

from sms.constants import SmsStatus
from sms.services import retry_pending


class Command(BaseCommand):
    help = "Send SMS that are queued or failed and still have attempts left."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, limit, **options):
        results = retry_pending(limit=limit)
        sent = sum(1 for s in results if s and s.status == SmsStatus.SENT)
        self.stdout.write(f"Tried {len(results)} SMS, {sent} sent.")
