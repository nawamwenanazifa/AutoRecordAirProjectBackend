from django.conf import settings
from django.db import models
from core.models import BaseModel
from finance.models.payment_model import Payment


class RefundStatus(models.TextChoices):
    PENDING = "pending", "Pending SM Approval"
    APPROVED = "approved", "Approved (Awaiting Director)"
    DECLINED = "declined", "Declined by SM"
    AUTHORIZED = "authorized", "Authorized (Awaiting Payment)"
    PROCESSED = "processed", "Refund Processed"


class Refund(BaseModel):
    payment = models.ForeignKey(
        Payment, related_name="refunds", on_delete=models.PROTECT
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    reason = models.TextField()

    status = models.CharField(
        max_length=20, choices=RefundStatus.choices,
        default=RefundStatus.PENDING, db_index=True
    )

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="refunds_requested",
        on_delete=models.SET_NULL, null=True
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="refunds_approved",
        on_delete=models.SET_NULL, null=True, blank=True
    )
    authorized_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="refunds_authorized",
        on_delete=models.SET_NULL, null=True, blank=True
    )
    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="refunds_processed",
        on_delete=models.SET_NULL, null=True, blank=True
    )

    manager_notes = models.TextField(blank=True)
    director_notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Refund #{self.id.hex[:8]} for {self.payment.invoice.reference_number}"