"""
requisitions/services/requisition_comment_service.py
====================================================

Comments (§4) and the timeline (§6) that renders the full conversation.
"""
from __future__ import annotations

from django.db import transaction

from core.services.audit import record_audit_log
from requisitions.constants import RequisitionAction
from requisitions.exceptions import (
    RequisitionCommentNotFound,
    RequisitionNotFound,
)
from requisitions.models import Requisition, RequisitionComment


@transaction.atomic
def add_comment(*, requisition_id, actor, body):
    """Attach a comment to a requisition. Any authenticated staff may
    comment — the audit trail records who said what and when."""
    if not body or not body.strip():
        from core.exceptions import BusinessRuleViolation
        raise BusinessRuleViolation(
            message="Comment body cannot be empty.",
            code="REQUISITION_COMMENT_EMPTY",
        )

    req = Requisition.objects.filter(pk=requisition_id).first()
    if req is None:
        raise RequisitionNotFound()

    comment = RequisitionComment.objects.create(
        requisition=req,
        author=actor,
        body=body.strip(),
        created_by=actor,
        updated_by=actor,
    )

    record_audit_log(
        actor=actor,
        action=RequisitionAction.COMMENT_ADDED,
        entity="requisitions.Requisition",
        entity_id=req.pk,
        extra={"comment_id": str(comment.pk)},
    )
    return comment


@transaction.atomic
def delete_comment(*, comment_id, actor):
    """Soft-delete a comment. Only the author or an admin should call
    this — the caller's role gates it at the view layer."""
    comment = RequisitionComment.objects.filter(pk=comment_id).first()
    if comment is None:
        raise RequisitionCommentNotFound()

    comment.delete(user=actor, reason="Comment withdrawn")
    return comment


__all__ = ["add_comment", "delete_comment"]