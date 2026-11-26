"""
requisitions/models/requisition_status_change_model.py
======================================================

Immutable audit trail of every status transition on a requisition.

§11 "Audit Readiness" requires each requisition to show who initiated,
who reviewed, who approved, who authorized, who paid, with timestamps.
The requisition's own columns capture the *current* actor for each
stage. This table captures the *sequence* — every transition, in
order, one row each, never edited, never deleted.

Why not just one row per requisition with a JSON column?
Because queries matter: "show me all requisitions that passed through
the Station Manager last quarter" is `filter(new_status=SENT_TO_...,
created_at__range=...)` on this table. A JSON blob would force a scan.

This table is written only by ``_transition`` in the workflow service.
Never edit a row here; if a transition was recorded wrong, that's a
bug to fix in the service, not to paper over with an UPDATE.
"""
from django.conf import settings
from django.db import models

from core.models import BaseModel
from requisitions.constants import RequisitionStatus
from requisitions.models.requisition_model import Requisition


class RequisitionStatusChange(BaseModel):
    requisition = models.ForeignKey(
        Requisition, related_name="status_history",
        on_delete=models.CASCADE,
        help_text="The requisition whose status changed.",
    )
    previous_status = models.CharField(
        max_length=32, choices=RequisitionStatus.choices,
        help_text="Status before the transition.",
    )
    new_status = models.CharField(
        max_length=32, choices=RequisitionStatus.choices,
        help_text="Status after the transition.",
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="requisition_status_changes",
        null=True, blank=True,
        on_delete=models.SET_NULL,
        help_text=(
            "Actor who performed the transition. Null if the account "
            "was later deleted — the audit row still names the event."
        ),
    )
    reason = models.TextField(
        blank=True, default="",
        help_text="Optional note attached to the transition (comment, decline reason).",
    )

    class Meta(BaseModel.Meta):
        # Chronological — the detail view's timeline reads in order.
        ordering = ["created_at"]
        verbose_name = "Requisition status change"
        verbose_name_plural = "Requisition status changes"
        indexes = [
            # Timeline query: "show the full history of this requisition."
            models.Index(fields=["requisition", "created_at"]),
        ]

    def __str__(self):
        return (
            f"{self.requisition.requisition_number}: "
            f"{self.previous_status} → {self.new_status}"
        )