"""
requisitions/api/permissions.py
===============================
Permission classes for the Requisition workflow.

Each workflow step is gated to the department the spec assigns it to
(Requisition spec §2 and §5). The service layer adds the rules that
need the record itself: correct predecessor status, and no
self-approval.
"""
from rest_framework.permissions import IsAuthenticated

from core.constants.roles.role_groups import (
    REQUISITION_DIRECTOR_AUTHORIZERS,
    REQUISITION_FINANCE_REVIEWERS,
    REQUISITION_PAYMENT_EXECUTORS,
    REQUISITION_SM_APPROVERS,
)
from core.permissions import RoleRequired


class CanCreateRequisition(IsAuthenticated):
    """Any staff member may raise a requisition (§5.A)."""


CanReviewRequisition = RoleRequired(REQUISITION_FINANCE_REVIEWERS)
CanApproveRequisition = RoleRequired(REQUISITION_SM_APPROVERS)
CanAuthorizePayment = RoleRequired(REQUISITION_DIRECTOR_AUTHORIZERS)
CanExecutePayment = RoleRequired(REQUISITION_PAYMENT_EXECUTORS)

__all__ = [
    "CanApproveRequisition",
    "CanAuthorizePayment",
    "CanCreateRequisition",
    "CanExecutePayment",
    "CanReviewRequisition",
]
