"""
requisitions/services/requisition_threshold_service.py
======================================================

"Threshold rules (e.g., large amounts require extra approval)" (§8).

The limit is set in the system (RequisitionSettings). At or above it, a
person who has not yet had a part in the requisition must approve it
while it is with the Director; only then can the Director authorize it.
No limit set means no extra approval.
"""
from django.db import transaction
from django.utils import timezone

from core.services.audit import record_audit_log
from requisitions.constants import RequisitionAction, RequisitionStatus
from requisitions.exceptions import InvalidTransition, SelfApprovalForbidden, ThresholdExceeded
from requisitions.models import Requisition, RequisitionComment, RequisitionSettings


def get_requisition_settings():
    row, _ = RequisitionSettings.objects.get_or_create(pk=1)
    return row


@transaction.atomic
def set_extra_approval_amount(*, actor, amount):
    row = get_requisition_settings()
    previous = row.extra_approval_amount
    if previous != amount:
        row.extra_approval_amount = amount
        row.updated_by = actor
        row.save()
        record_audit_log(
            actor=actor, action="requisition.settings_updated", entity="requisitions.RequisitionSettings",
            entity_id=row.pk,
            extra={"extra_approval_amount": {
                "from": str(previous) if previous is not None else None,
                "to": str(amount) if amount is not None else None,
            }},
        )
    return row


def needs_extra_approval(requisition, settings=None):
    """Whether the rule applies. The limit is in UGX, so an amount in
    another currency always needs the extra approval. Pass ``settings``
    when asking about many requisitions."""
    limit = (settings or get_requisition_settings()).extra_approval_amount
    if limit is None:
        return False
    return requisition.currency != "UGX" or requisition.amount_requested >= limit


def check_extra_approval(requisition, *, director):
    """Refuse the Director's authorization while the extra approval is missing."""
    if not needs_extra_approval(requisition):
        return
    if requisition.extra_approved_at is None:
        raise ThresholdExceeded()
    if requisition.extra_approver_id == director.pk:
        raise SelfApprovalForbidden(
            message="You gave the extra approval, so someone else must authorize the payment.",
        )


@transaction.atomic
def extra_approve(*, requisition_id, actor, comment=""):
    from requisitions.services.requisition_workflow_service import (
        _assert_actor_not_requester, _assert_status, _get_requisition,
    )

    req = _get_requisition(requisition_id)
    _assert_status(req, RequisitionStatus.SENT_TO_DIRECTOR)
    _assert_actor_not_requester(req, actor)
    if not needs_extra_approval(req):
        raise InvalidTransition(message="This requisition does not need an extra approval.")
    if req.extra_approved_at is not None:
        raise InvalidTransition(message="The extra approval was already given.")
    if actor.pk in {req.finance_reviewer_id, req.station_manager_id}:
        raise SelfApprovalForbidden(
            message="You already reviewed this requisition. The extra approval must come from someone else.",
        )

    req.extra_approver = actor
    req.extra_approved_at = timezone.now()
    req.updated_by = actor
    req.save(update_fields=["extra_approver", "extra_approved_at", "updated_by", "updated_at"])
    if comment.strip():
        RequisitionComment.objects.create(
            requisition=req, author=actor, body=comment.strip(), created_by=actor, updated_by=actor,
        )
    record_audit_log(
        actor=actor, action=RequisitionAction.EXTRA_APPROVED, entity="requisitions.Requisition",
        entity_id=req.pk, extra={"amount": str(req.amount_requested), "comment": comment.strip()},
    )
    return Requisition.objects.get(pk=req.pk)


__all__ = [
    "check_extra_approval",
    "extra_approve",
    "get_requisition_settings",
    "needs_extra_approval",
    "set_extra_approval_amount",
]
