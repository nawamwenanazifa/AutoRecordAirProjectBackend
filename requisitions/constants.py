"""
requisitions/constants.py
=========================

Module-local choices for the Requisition & Payment Authorization
workflow (spec pages 12–22).

The 11-state lifecycle defined here is the heart of the module. Every
transition is listed explicitly; the service layer refuses any move
not on this list, so this file is the authoritative description of
what the workflow allows.

RequisitionCategory is imported from finance.constants (not
re-declared). A requisition that gets paid produces an Expense, so the
categories must match. A category change in Finance flows through
automatically.
"""
from django.db import models

from finance.constants import ExpenseCategory as RequisitionCategory  # noqa: F401


# =============================================================================
# LIFECYCLE — the 11 states from the Requisition spec (§3)
# -----------------------------------------------------------------------------
# Below is the full state machine as a diagram. Every arrow is one
# method in requisitions.services.requisition_workflow_service. Adding a
# new state means updating both this diagram and that service — they
# must never drift apart.
# =============================================================================

class FinanceRecommendation(models.TextChoices):
    """What Finance advises when it sends a request up (§5)."""
    APPROVE = "approve", "Recommends approval"
    REJECT = "reject", "Recommends rejection"


class RequisitionStatus(models.TextChoices):
    """
        DRAFT
         │  submit_requisition                (Requestor)
         ▼
        SUBMITTED
         │  finance_receive                   (Finance)
         ▼
        UNDER_FINANCE_REVIEW ── finance_return → DRAFT (also from either declined state)
         │  finance_forward_to_station_manager (Finance)
         ▼
        SENT_TO_STATION_MANAGER
         ├──▶ DECLINED_BY_STATION_MANAGER      (returned to Finance)
         │      ├─ finance_forward_to_station_manager → SENT_TO_STATION_MANAGER
         │      └─ close_requisition                  → CLOSED
         │
         └──▶ APPROVED_BY_STATION_MANAGER
               │  finance_send_to_director     (Finance)
               ▼
              SENT_TO_DIRECTOR
               ├──▶ DECLINED_BY_DIRECTOR      (returned to Finance)
               │      ├─ finance_send_to_director → SENT_TO_DIRECTOR
               │      └─ close_requisition        → CLOSED
               │
               └──▶ AUTHORIZED               (large amounts: extra_approve first)
                     │  execute_payment        (Accountant)
                     ▼
                    PAYMENT_PROCESSED
                     │  close_requisition      (Finance)
                     ▼
                    CLOSED                    (terminal)

    Only CLOSED is terminal. A declined requisition is "returned to
    Finance" (spec §3 table), which may send it up again with a comment
    or close it. `Requisition.is_open` is True for every state but
    CLOSED.
    """
    DRAFT = "draft", "Draft"
    SUBMITTED = "submitted", "Submitted"
    UNDER_FINANCE_REVIEW = "under_finance_review", "Under Finance Review"
    SENT_TO_STATION_MANAGER = "sent_to_station_manager", "Sent to Station Manager"
    DECLINED_BY_STATION_MANAGER = (
        "declined_by_station_manager", "Declined by Station Manager",
    )
    APPROVED_BY_STATION_MANAGER = (
        "approved_by_station_manager", "Approved by Station Manager",
    )
    SENT_TO_DIRECTOR = "sent_to_director", "Sent to Director"
    DECLINED_BY_DIRECTOR = "declined_by_director", "Declined by Director"
    AUTHORIZED = "authorized", "Authorized"
    PAYMENT_PROCESSED = "payment_processed", "Payment Processed"
    CLOSED = "closed", "Closed"


# =============================================================================
# AUDIT ACTION LABELS
# -----------------------------------------------------------------------------
# The action strings written to core.AuditLog. Kept here (not scattered
# as string literals in the service) so every report or filter that
# groups by action uses the same vocabulary, and a rename is one edit
# instead of a grep.
# =============================================================================

class RequisitionAction(models.TextChoices):
    CREATED = "requisition.created", "Created"
    SUBMITTED = "requisition.submitted", "Submitted"
    FINANCE_RECEIVED = "requisition.finance_received", "Received by Finance"
    FINANCE_RETURNED = "requisition.finance_returned", "Returned to the requester by Finance"
    FINANCE_FORWARDED = "requisition.finance_forwarded", "Forwarded by Finance"
    STATION_MANAGER_APPROVED = "requisition.sm_approved", "Approved by Station Manager"
    STATION_MANAGER_DECLINED = "requisition.sm_declined", "Declined by Station Manager"
    DIRECTOR_AUTHORIZED = "requisition.authorized", "Authorized by Director"
    DIRECTOR_DECLINED = "requisition.dir_declined", "Declined by Director"
    EXTRA_APPROVED = "requisition.extra_approved", "Extra approval given"
    PAYMENT_EXECUTED = "requisition.payment_executed", "Payment executed"
    CLOSED = "requisition.closed", "Closed"
    COMMENT_ADDED = "requisition.comment_added", "Comment added"
    DOCUMENT_ATTACHED = "requisition.document_attached", "Document attached"


__all__ = ["FinanceRecommendation", "RequisitionAction", "RequisitionCategory", "RequisitionStatus"]