"""
hr/services/performance_service.py
==================================

Write operations for PerformanceReview.

Rules:
- Reviewer must not be the reviewed user.
- Period end >= period start.
- Once created, a review is immutable — corrections are written as a
  new review. No update service is provided.
"""
from __future__ import annotations

from django.db import transaction

from core.services.audit import record_audit_log
from hr.exceptions import CannotReviewSelf, LeaveDatesInvalid
from hr.models import PerformanceReview


@transaction.atomic
def create_review(
    *,
    user,
    reviewed_by,
    period_start,
    period_end,
    rating,
    notes="",
    actor,
):
    """Create a performance review.

    Raises:
        CannotReviewSelf: actor attempted to review themselves.
        LeaveDatesInvalid: period_end < period_start.
    """
    if user.pk == reviewed_by.pk:
        raise CannotReviewSelf(
            message="You cannot write a performance review for yourself.",
        )

    if period_end < period_start:
        raise LeaveDatesInvalid(
            message="Review period end must be on or after start.",
            code="HR_REVIEW_PERIOD_INVALID",
        )

    review = PerformanceReview.objects.create(
        user=user,
        reviewed_by=reviewed_by,
        period_start=period_start,
        period_end=period_end,
        rating=rating,
        notes=notes,
        created_by=actor,
        updated_by=actor,
    )

    record_audit_log(
        actor=actor,
        action="performance.review.created",
        entity="hr.PerformanceReview",
        entity_id=review.pk,
        extra={
            "user_id": str(user.pk),
            "reviewed_by_id": str(reviewed_by.pk),
            "rating": rating,
            "period_start": str(period_start),
            "period_end": str(period_end),
        },
    )
    return review


__all__ = ["create_review"]