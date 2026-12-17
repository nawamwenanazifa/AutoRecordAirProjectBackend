"""
requisitions/models/requisition_document_model.py
=================================================

Supporting documents attached to a requisition (§4).

Files are stored under requisition_documents/YYYY/MM/ so the
filesystem (or bucket) stays navigable as the volume grows. The
`original_filename` is captured separately from the storage path so
the display name survives a storage-backend migration.

Documents are soft-deleted alongside everything else in the system.
Once a requisition is CLOSED or DECLINED, `is_open` is False and both
attach and remove are refused at the service layer — what was approved
is what remains on file.
"""
from django.conf import settings
from django.db import models
from core.files import RandomUploadPath
from core.validators.uploads import validate_document_upload

from core.models import BaseModel
from requisitions.models.requisition_model import Requisition


class RequisitionDocument(BaseModel):
    requisition = models.ForeignKey(
        Requisition, related_name="documents",
        on_delete=models.CASCADE,
        help_text="The requisition this document supports.",
    )
    file = models.FileField(
        upload_to=RandomUploadPath("requisition_documents/%Y/%m"), validators=[validate_document_upload],
        help_text="The uploaded file. Path is date-partitioned.",
    )
    original_filename = models.CharField(
        max_length=255,
        help_text=(
            "The filename as uploaded, so the display name is stable "
            "regardless of storage-path conventions."
        ),
    )
    description = models.CharField(
        max_length=255, blank=True, default="",
        help_text="Optional note about what the file shows.",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="requisition_documents_uploaded",
        null=True, blank=True,
        on_delete=models.SET_NULL,
    )

    class Meta(BaseModel.Meta):
        ordering = ["created_at"]
        verbose_name = "Requisition document"
        verbose_name_plural = "Requisition documents"

    def __str__(self):
        return f"{self.original_filename} (for {self.requisition.requisition_number})"