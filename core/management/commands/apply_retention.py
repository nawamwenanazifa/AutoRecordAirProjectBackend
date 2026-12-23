"""python manage.py apply_retention [--dry-run]

Deletes personal data the system no longer needs, per the retention
schedule in docs/DATA_PROTECTION.md (Data Protection and Privacy Act
2019, s.18: keep personal data no longer than its purpose needs).

  * staff activity log entries (who did what, from which address)
    older than ACTIVITY_LOG_RETENTION_DAYS (365);
  * notifications that were read more than NOTIFICATION_RETENTION_DAYS
    (180) ago;
  * sign-in lockout counters that have expired;
  * expired sign-in tokens (simplejwt's flushexpiredtokens).

Financial, payroll and HR records and the audit log are kept: tax and
employment law require them for years, and the audit log is the
system's own accountability record. Run it weekly from cron.
"""
from datetime import timedelta

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone


class Command(BaseCommand):
    help = "Delete personal data that is past its retention period."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Only count what would be deleted.")

    def handle(self, *args, **opts):
        from accounts.models import SignInLockout
        from clients.models import ClientAccessCode
        from core.services.audit import record_audit_log
        from logs.models import StaffActivityLog
        from notifications.models import Notification

        now = timezone.now()
        activity_days = int(getattr(settings, "ACTIVITY_LOG_RETENTION_DAYS", 365))
        notification_days = int(getattr(settings, "NOTIFICATION_RETENTION_DAYS", 180))

        targets = {
            "staff activity entries": StaffActivityLog._base_manager.filter(
                created_at__lt=now - timedelta(days=activity_days)
            ),
            "read notifications": Notification._base_manager.filter(
                is_read=True, read_at__lt=now - timedelta(days=notification_days)
            ),
            "expired lockout counters": SignInLockout.objects.filter(
                Q(locked_until__lt=now) | Q(locked_until__isnull=True, first_failure_at__lt=now - timedelta(days=1))
            ),
            "old client sign-in codes": ClientAccessCode.objects.filter(created_at__lt=now - timedelta(days=2)),
        }
        counts = {}
        for label, qs in targets.items():
            counts[label] = qs.count()
            if not opts["dry_run"]:
                qs.delete()

        if opts["dry_run"]:
            self.stdout.write("Would delete: " + ", ".join(f"{n} {label}" for label, n in counts.items()))
            return

        call_command("flushexpiredtokens", verbosity=0)
        record_audit_log(
            actor=None, action="privacy.retention_applied", entity="system", entity_id="retention",
            extra={**counts, "activity_days": activity_days, "notification_days": notification_days},
        )
        self.stdout.write(self.style.SUCCESS(
            "Deleted: " + ", ".join(f"{n} {label}" for label, n in counts.items()) + "; expired tokens flushed."
        ))
