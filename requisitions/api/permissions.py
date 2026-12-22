"""
requisitions/api/permissions.py
===============================
Permission classes for the Requisition workflow.

Each workflow step is a capability (core/access/capabilities.py): by
default the department the spec assigns it to (Requisition spec §2 and
§5), changeable in Settings. The service layer adds the rules that need
the record itself: correct predecessor status, and no self-approval.
"""
from rest_framework.permissions import IsAuthenticated

from core.permissions import Capability


class CanCreateRequisition(IsAuthenticated):
    """Any signed-in staff member may raise a requisition (spec §2)."""


CanReviewRequisition = Capability("requisition.review")
CanApproveRequisition = Capability("requisition.approve")
CanAuthorizePayment = Capability("requisition.authorize_payment")
CanGiveExtraApproval = Capability("requisition.extra_approve")
CanSetRequisitionRules = Capability("requisition.manage_rules")
CanExecutePayment = Capability("requisition.execute_payment")

__all__ = [
    "CanApproveRequisition",
    "CanAuthorizePayment",
    "CanCreateRequisition",
    "CanExecutePayment",
    "CanGiveExtraApproval",
    "CanReviewRequisition",
    "CanSetRequisitionRules",
]
