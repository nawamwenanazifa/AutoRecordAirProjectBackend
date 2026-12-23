"""finance/models/journal_model.py — entries the accountant makes by hand.

The general ledger is worked out from invoices, payments, refunds, expenses
and petty cash. A journal entry records what those don't: opening balances,
capital, loans, equipment and depreciation."""
from django.conf import settings
from django.db import models

from core.models import BaseModel
from finance.accounts import ACCOUNT_CHOICES


class JournalStatus(models.TextChoices):
    PENDING = "pending", "Waiting for approval"
    POSTED = "posted", "Posted"
    REJECTED = "rejected", "Rejected"


class JournalEntry(BaseModel):
    reference_number = models.CharField(max_length=32, unique=True, db_index=True)
    date = models.DateField(db_index=True)
    description = models.CharField(max_length=255)
    status = models.CharField(
        max_length=10, choices=JournalStatus.choices, default=JournalStatus.PENDING, db_index=True,
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="journal_entries_decided",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta(BaseModel.Meta):
        ordering = ["-date", "-created_at"]
        verbose_name_plural = "Journal entries"

    def __str__(self):
        return f"{self.reference_number}: {self.description}"


class JournalLine(models.Model):
    entry = models.ForeignKey(JournalEntry, related_name="lines", on_delete=models.CASCADE)
    account = models.CharField(max_length=4, choices=ACCOUNT_CHOICES)
    debit = models.DecimalField(max_digits=16, decimal_places=2, default=0)
    credit = models.DecimalField(max_digits=16, decimal_places=2, default=0)

    class Meta:
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(debit__gt=0, credit=0) | models.Q(debit=0, credit__gt=0),
                name="journal_line_one_side",
            ),
        ]
