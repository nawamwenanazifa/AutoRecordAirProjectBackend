"""
hr/models/leave_model.py
========================

Leave request with an approval workflow.

§2.D lists leave management as optional. It is built because the
Requisition module's "no self-approval" rule (§5.A) applies here too —
a staff member cannot approve their own leave, and the workflow states
must be explicit.

Lifecycle
---------
    PENDING ──approve──▶ APPROVED
    PENDING ──reject───▶ REJECTED
    PENDING ──cancel───▶ CANCELLED  (by requestor, before decision)
    APPROVED ──cancel──▶ CANCELLED  (by requestor, if leave hasn't started)

State transitions are enforced in hr.services.leave_service. This model
only stores the state and its metadata.

Design rules
------------
- One row per request. Never mutated into a different user's request.
- ``decided_by`` and ``cancelled_by`` are SET_NULL so that deleting a
  User (which should only happen for defunct accounts) never erases
  the leave history of the other party.
- Overlap prevention is enforced by the service (Django has no native
  range-overlap constraint for date columns). The partial unique
  constraint below only prevents duplicate (user, start, end) tuples.
"""
from django.conf import settings
from django.db import models

from core.models import BaseModel
from hr.constants import LeaveStatus, LeaveType
from hr.managers.leave_manager import ActiveLeaveManager, AllLeaveManager


class Leave(BaseModel):
    """
    A staff member's leave request.

    Invariant: for a given user, no two APPROVED leaves overlap in date
    range. Enforced at the service layer (see hr.services.leave_service).
    """

    # --- Identity -----------------------------------------------------------
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="leave_requests",
        on_delete=models.CASCADE,
        help_text="The staff member requesting leave.",
    )

    # --- Request details ----------------------------------------------------
    leave_type = models.CharField(
        max_length=20,
        choices=LeaveType.choices,
        db_index=True,
    )
    start_date = models.DateField(db_index=True)
    end_date = models.DateField(db_index=True)
    reason = models.TextField(
        help_text="Justification for the leave. Required.",
    )

    # --- Status -------------------------------------------------------------
    status = models.CharField(
        max_length=20,
        choices=LeaveStatus.choices,
        default=LeaveStatus.PENDING,
        db_index=True,
    )

    # --- Decision (set when status moves to APPROVED or REJECTED) -----------
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="leave_decisions",
        null=True, blank=True,
        on_delete=models.SET_NULL,
        help_text="Approver who approved or rejected this request.",
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_reason = models.TextField(
        blank=True, default="",
        help_text="Approver's note. Required when rejecting.",
    )

    # --- Cancellation (set when status moves to CANCELLED) ------------------
    cancelled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="leave_cancellations",
        null=True, blank=True,
        on_delete=models.SET_NULL,
    )
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_reason = models.TextField(blank=True, default="")

    # --- Managers -----------------------------------------------------------
    objects = ActiveLeaveManager()
    all_objects = AllLeaveManager()

    class Meta(BaseModel.Meta):
        ordering = ["-start_date", "-created_at"]
        verbose_name = "Leave request"
        verbose_name_plural = "Leave requests"
        indexes = [
            models.Index(fields=["user", "-start_date"]),
            models.Index(fields=["status", "start_date"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(end_date__gte=models.F("start_date")),
                name="leave_end_on_or_after_start",
            ),
            models.UniqueConstraint(
                fields=["user", "start_date", "end_date"],
                condition=models.Q(is_deleted=False),
                name="unique_leave_per_user_range",
            ),
        ]

    def __str__(self):
        return f"{self.user} — {self.get_leave_type_display()} ({self.start_date} → {self.end_date})"

    @property
    def duration_days(self):
        """Inclusive day count between start_date and end_date."""
        return (self.end_date - self.start_date).days + 1

    @property
    def is_decided(self):
        """True once the request has left PENDING."""
        return self.status != LeaveStatus.PENDING

    @property
    def is_open(self):
        """True while the request can still be decided or cancelled."""
        return self.status == LeaveStatus.PENDING


__all__ = ["Leave"]