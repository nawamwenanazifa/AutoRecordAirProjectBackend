"""
requisitions/models/requisition_model.py
========================================

The Requisition — one internal expenditure request moving through the
approval workflow (spec §4).

Design notes
------------
1. **All workflow metadata lives on this row.** Rather than a
   normalized event table, the "who decided when" fields
   (finance_reviewer + finance_reviewed_at, station_manager +
   sm_decided_at, etc.) are columns here. The full audit trail —
   every transition, every comment — is in the related tables
   (RequisitionStatusChange, RequisitionComment). This split means
   the detail view renders in one query and the history is complete
   without joins.

2. **Requester vs. actor.** `requester` is the person the requisition
   is for. `created_by` (from BaseModel) is who typed it in. They are
   usually the same; they can differ when HR Officer or Admin creates
   on behalf of someone else.

3. **All approval FKs are SET_NULL.** If a Finance Officer's account
   is later deactivated and deleted, the requisition still records
   that a decision was made, just not by whom. That's acceptable:
   the immutable status history row still names the actor at the
   moment of the decision.

4. **Category is shared with Finance.** An authorized requisition
   becomes an Expense, so the category must match. Imported from
   finance.constants to guarantee they never drift.
"""
from django.conf import settings
from django.db import models

from accounts.models import Department
from core.constants.choices import PaymentMethod
from core.models import BaseModel
from core.utils.money import ForeignAmountMixin
from finance.constants import ExpenseCategory as RequisitionCategory
from requisitions.constants import FinanceRecommendation, RequisitionStatus
from requisitions.managers.requisition_manager import (
    ActiveRequisitionManager,
    AllRequisitionManager,
)


class Requisition(ForeignAmountMixin, BaseModel):

    # -------------------------------------------------------------------------
    # IDENTITY
    # -------------------------------------------------------------------------

    requisition_number = models.CharField(
        max_length=32, unique=True, editable=False, db_index=True,
        help_text="Auto-generated, e.g. REQ-20261015-000123.",
    )
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="requisitions_submitted",
        on_delete=models.PROTECT,
        help_text="The staff member the requisition is for. Usually == created_by.",
    )
    department = models.ForeignKey(
        Department, related_name="requisitions",
        null=True, blank=True,
        on_delete=models.SET_NULL,
        help_text="Optional department this expenditure is for. Used in reports.",
    )

    # -------------------------------------------------------------------------
    # WHAT & WHY (§4 "Basic Information")
    # -------------------------------------------------------------------------

    category = models.CharField(
        max_length=20,
        choices=RequisitionCategory.choices,
        db_index=True,
        help_text="Equipment, Marketing, Utilities, Maintenance, etc.",
    )
    description = models.TextField(
        help_text="What the requisition is for.",
    )
    justification = models.TextField(
        help_text="Why this expenditure is necessary.",
    )

    # -------------------------------------------------------------------------
    # MONEY (§4 "Amount Requested")
    # -------------------------------------------------------------------------

    amount_requested = models.DecimalField(
        max_digits=14, decimal_places=2,
        help_text="The amount being requested, in the station currency.",
    )
    currency = models.CharField(max_length=3, default="UGX")

    # -------------------------------------------------------------------------
    # BUDGET (§4 "Budget Line (if applicable)")
    # -------------------------------------------------------------------------

    payee = models.CharField(
        max_length=200, blank=True, default="",
        help_text=(
            "Supplier or person to be paid. Blank means the requester. "
            "Groups the payables report by supplier."
        ),
    )

    budget_line = models.CharField(
        max_length=100, blank=True, default="",
        help_text="Name of the budget chosen. Free text on older requisitions.",
    )
    budget = models.ForeignKey(
        "finance.Budget", related_name="requisitions",
        null=True, blank=True, on_delete=models.SET_NULL,
        help_text="The approved budget this is paid from. Without one, the department's budget is checked.",
    )

    # -------------------------------------------------------------------------
    # WORKFLOW STATE
    # -------------------------------------------------------------------------

    status = models.CharField(
        max_length=32,
        choices=RequisitionStatus.choices,
        default=RequisitionStatus.DRAFT,
        db_index=True,
        help_text="See RequisitionStatus for the full state machine diagram.",
    )

    # -------------------------------------------------------------------------
    # STAGE TIMESTAMPS
    # -------------------------------------------------------------------------
    # One per workflow stage. Set by the workflow service as each
    # transition fires. NULL means "this stage has not been reached".
    # These power the detail view's timeline without joining the
    # status_history table.

    submitted_at = models.DateTimeField(null=True, blank=True)
    finance_reviewed_at = models.DateTimeField(null=True, blank=True)
    sm_decided_at = models.DateTimeField(null=True, blank=True)
    director_decided_at = models.DateTimeField(null=True, blank=True)
    payment_processed_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    # -------------------------------------------------------------------------
    # STAGE ACTORS
    # -------------------------------------------------------------------------
    # Set alongside the timestamps. `finance_reviewer` also serves as
    # "currently with Finance" — the detail view displays it as the
    # active holder until the next stage overwrites the field.

    finance_reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="requisitions_finance_reviewed",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    finance_recommendation = models.CharField(
        max_length=10, choices=FinanceRecommendation.choices, blank=True, default="",
    )
    station_manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="requisitions_sm_decided",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    director = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="requisitions_director_decided",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    # Second approval of a large amount (§8 "Threshold rules"), given while
    # the requisition is with the Director. See RequisitionSettings.
    extra_approver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="requisitions_extra_approved",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    extra_approved_at = models.DateTimeField(null=True, blank=True)
    payment_executed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="requisitions_payments_executed",
        null=True, blank=True, on_delete=models.SET_NULL,
    )

    # -------------------------------------------------------------------------
    # PAYMENT (§4 "Payment Reference Number")
    # -------------------------------------------------------------------------

    payment_reference = models.CharField(
        max_length=64, blank=True, default="",
        help_text="Bank ref, cheque number, or transaction id from the actual payment.",
    )

    payment_method = models.CharField(
        max_length=20, choices=PaymentMethod.choices, blank=True, default="",
        help_text="How it was paid. Carried to the expense, so the cashbook is right.",
    )

    # -------------------------------------------------------------------------
    # MANAGERS
    # -------------------------------------------------------------------------

    objects = ActiveRequisitionManager()
    all_objects = AllRequisitionManager()

    # -------------------------------------------------------------------------
    # META
    # -------------------------------------------------------------------------

    class Meta(BaseModel.Meta):
        ordering = ["-created_at"]
        verbose_name = "Requisition"
        verbose_name_plural = "Requisitions"
        indexes = [
            # Approver-dashboard queries: "what's in my queue right now?"
            models.Index(fields=["status", "-created_at"]),
            # Requestor's own list: "what did I submit?"
            models.Index(fields=["requester", "status"]),
            # Departmental reporting: "what's the spend by department?"
            models.Index(fields=["department", "status"]),
        ]
        constraints = [
            # §8 sanity: a requisition for zero or negative money is a
            # bug in the caller, not a legitimate request.
            models.CheckConstraint(
                condition=models.Q(amount_requested__gt=0),
                name="requisition_amount_positive",
            ),
        ]

    def __str__(self):
        return (
            f"{self.requisition_number} — "
            f"{self.amount_requested} {self.currency} "
            f"({self.get_status_display()})"
        )

    # -------------------------------------------------------------------------
    # DERIVED HELPERS
    # -------------------------------------------------------------------------
    # These three flags are the only business meaning the API needs to
    # expose about a requisition's state. Everything else — "who is
    # holding it right now?", "what are the pending steps?" — derives
    # from `status` at the view layer.

    @property
    def is_open(self):
        """True unless the requisition is CLOSED.

        Declined requisitions are returned to Finance (spec §3) and stay
        open until Finance re-forwards or closes them. Documents can
        only be added/removed while is_open; the detail view renders an
        "open" badge."""
        return self.status != RequisitionStatus.CLOSED

    @property
    def is_authorized(self):
        """True once the Director has authorized (or a later stage
        has been reached, which implies authorization). A requisition
        closed without payment was declined, not authorized."""
        return self.status == RequisitionStatus.AUTHORIZED or self.is_paid

    @property
    def is_paid(self):
        """True once payment has been recorded."""
        return self.payment_processed_at is not None