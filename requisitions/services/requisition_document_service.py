"""
requisitions/services/requisition_document_service.py
=====================================================

Supporting-document handling (§4 "Supporting Documents (upload)").

Documents are attachments — PDFs, photos, quotes — that support the
requisition. They may be added or removed while the requisition is
live. Once the requisition reaches a terminal state (CLOSED,
DECLINED), the document set is frozen: what was approved is what
remains on file.
"""
from __future__ import annotations

from django.db import transaction

from core.services.audit import record_audit_log
from requisitions.constants import RequisitionAction
from requisitions.exceptions import (
    RequisitionDocumentNotFound,
    RequisitionNotFound,
)
from requisitions.models import Requisition, RequisitionDocument


# =============================================================================
# PUBLIC OPERATIONS
# =============================================================================

@transaction.atomic
def attach_document(*, requisition_id, actor, uploaded_file, description=""):
    """Attach a supporting document to a requisition.

    ``original_filename`` is captured separately from the file's
    storage path, so the display name survives any storage-backend
    change (e.g. moving from local disk to S3) that would rewrite the
    URL.

    Raises
    ------
    RequisitionNotFound
    BusinessRuleViolation — requisition is CLOSED or DECLINED.
    """
    req = Requisition.objects.filter(pk=requisition_id).first()
    if req is None:
        raise RequisitionNotFound()

    if not req.is_open:
        from core.exceptions import BusinessRuleViolation
        raise BusinessRuleViolation(
            message="Documents cannot be attached to a closed or declined requisition.",
            code="REQUISITION_DOCUMENT_LOCKED",
        )

    from core.validators.uploads import check_upload

    check_upload(uploaded_file)
    doc = RequisitionDocument.objects.create(
        requisition=req,
        file=uploaded_file,
        original_filename=getattr(uploaded_file, "name", "document"),
        description=description or "",
        uploaded_by=actor,
        created_by=actor,
        updated_by=actor,
    )

    record_audit_log(
        actor=actor,
        action=RequisitionAction.DOCUMENT_ATTACHED,
        entity="requisitions.Requisition",
        entity_id=req.pk,
        extra={
            "document_id": str(doc.pk),
            "filename": doc.original_filename,
        },
    )
    return doc


@transaction.atomic
def remove_document(*, document_id, actor):
    """Soft-delete a document. Only while the requisition is open.

    Same freeze rule as attach_document: terminal requisitions keep
    their document set intact."""
    doc = RequisitionDocument.objects.filter(pk=document_id).first()
    if doc is None:
        raise RequisitionDocumentNotFound()

    if not doc.requisition.is_open:
        from core.exceptions import BusinessRuleViolation
        raise BusinessRuleViolation(
            message="Documents cannot be removed from a closed or declined requisition.",
            code="REQUISITION_DOCUMENT_LOCKED",
        )

    doc.delete(user=actor, reason="Document withdrawn")
    return doc


__all__ = ["attach_document", "remove_document"]