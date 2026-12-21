"""Re-send emails and SMS that have not gone out yet.

New messages are sent the moment they are created; this catches the
ones that failed (provider down, no network) and tries again with
growing gaps, up to OUTBOX_MAX_ATTEMPTS times.

    python manage.py send_pending_messages            # once (cron)
    python manage.py send_pending_messages --every 60 # keep running
"""
import time

from django.core.management.base import BaseCommand
from django.db import close_old_connections

from outbox.constants import Status
from outbox.services import retry_pending


class Command(BaseCommand):
    help = "Send queued or failed emails and SMS that still have attempts left."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=200)
        parser.add_argument("--every", type=int, default=0,
                            help="Keep running, checking every N seconds.")

    def _once(self, limit):
        results = [m for m in retry_pending(limit=limit) if m is not None]
        sent = sum(1 for m in results if m.status == Status.SENT)
        failed = len(results) - sent
        if results or not self._looping:
            self.stdout.write(f"Tried {len(results)} message(s): {sent} sent, {failed} failed.")

    def handle(self, *args, limit, every, **options):
        self._looping = every > 0
        if not self._looping:
            self._once(limit)
            return
        self.stdout.write(f"Sending pending messages every {every} seconds.")
        while True:
            try:
                self._once(limit)
            except Exception as exc:  # noqa: BLE001 — keep the loop alive
                self.stderr.write(f"send_pending_messages: {exc}")
            finally:
                close_old_connections()
            time.sleep(every)
