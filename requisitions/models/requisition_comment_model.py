"""
requisitions/models/requisition_comment_model.py
================================================

Comments attached to a requisition at any point in the workflow.

Why a normalized Comment table instead of three fields
-------------------------------------------------------
§4 of the spec lists three separate comment fields — "Finance
Comment", "Station Manager Comment", "Director Comment". A single
normalized table captures all three plus the requestor's own notes,
and lets the detail view render the whole conversation in
chronological order without a three-way union.

The comment's role context is implicit in the `author`'s role at the
time the comment was written — the reader can see "posted by Finance"
if they know who the Finance Officer is. The alternative (a
stage=choice on the comment) would freeze the role at write time,
which is worse for reporting if a user's role later changes.
"""
from django.conf import settings
from django.db import models

from core.models import BaseModel
from requisitions.models.requisition_model import Requisition


class RequisitionComment(BaseModel):
    requisition = models.ForeignKey(
        Requisition, related_name="comments",
        on_delete=models.CASCADE,
        help_text="The requisition this comment belongs to.",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="requisition_comments",
        null=True, blank=True,
        on_delete=models.SET_NULL,
        help_text="Null only if the author's account is later deleted.",
    )
    body = models.TextField(
        help_text="The comment text.",
    )

    class Meta(BaseModel.Meta):
        # Chronological: the timeline reads top-to-bottom.
        ordering = ["created_at"]
        verbose_name = "Requisition comment"
        verbose_name_plural = "Requisition comments"

    def __str__(self):
        return f"Comment by {self.author} on {self.requisition.requisition_number}"