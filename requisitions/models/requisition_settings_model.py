"""Station-wide rules for requisitions (Requisition spec §8)."""
from django.conf import settings
from django.db import models


class RequisitionSettings(models.Model):
    """One row. Always read through ``get_requisition_settings``."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    extra_approval_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text="Requisitions of this amount (UGX) or more need an extra approval. Empty: none do.",
    )
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="+",
        null=True, blank=True, on_delete=models.SET_NULL,
    )

    class Meta:
        verbose_name = "Requisition settings"
        verbose_name_plural = "Requisition settings"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    def __str__(self):
        return "Requisition settings"
