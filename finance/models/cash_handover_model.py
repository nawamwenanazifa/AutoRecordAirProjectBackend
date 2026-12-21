"""finance/models/cash_handover_model.py

End-of-shift cash handover. The cashier who worked the shift counts the
cash in the drawer and hands it over; the system records what they
collected (cash payments they recorded that day), how long they were
clocked in, what they actually handed over and the difference. Someone
else on the finance desk then acknowledges receipt (maker-checker).
"""
from django.conf import settings
from django.db import models

from core.models import BaseModel


class CashHandoverStatus(models.TextChoices):
    SUBMITTED = "submitted", "Handed over, awaiting receipt"
    RECEIVED = "received", "Received"


class CashHandover(BaseModel):
    reference_number = models.CharField(max_length=40, unique=True, db_index=True)
    handed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="cash_handovers",
        on_delete=models.PROTECT,
        help_text="Cashier who worked the shift and hands the cash over.",
    )
    shift_date = models.DateField(db_index=True)

    # From the cashier's attendance for the shift date.
    clock_in = models.TimeField(null=True, blank=True)
    clock_out = models.TimeField(null=True, blank=True)
    shift_minutes = models.PositiveIntegerField(null=True, blank=True)

    # What the system says the cashier took in during the shift.
    cash_collected = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_receipts = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    receipts_count = models.PositiveIntegerField(default=0)

    amount_handed_over = models.DecimalField(max_digits=14, decimal_places=2)
    variance = models.DecimalField(
        max_digits=14, decimal_places=2, default=0,
        help_text="Handed over minus cash collected: negative is a shortage.",
    )
    currency = models.CharField(max_length=3, default="UGX")
    notes = models.TextField(blank=True, default="")

    status = models.CharField(
        max_length=20, choices=CashHandoverStatus.choices,
        default=CashHandoverStatus.SUBMITTED, db_index=True,
    )
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="cash_handovers_received",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    received_at = models.DateTimeField(null=True, blank=True)

    class Meta(BaseModel.Meta):
        ordering = ("-shift_date", "-created_at")
        constraints = [
            models.UniqueConstraint(
                fields=["handed_by", "shift_date"],
                condition=models.Q(is_deleted=False),
                name="uniq_cash_handover_per_shift",
            ),
            models.CheckConstraint(
                condition=models.Q(amount_handed_over__gte=0),
                name="cash_handover_amount_not_negative",
            ),
        ]

    def __str__(self):
        return f"{self.reference_number} — {self.handed_by} {self.shift_date}"


__all__ = ["CashHandover", "CashHandoverStatus"]
