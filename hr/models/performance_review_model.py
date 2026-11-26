"""
hr/models/performance_review_model.py
=====================================

Periodic performance review of a staff member.

§2.D lists performance tracking as a feature. The model captures:
- who was reviewed (``user``)
- who reviewed them (``reviewed_by``)
- the review period (start, end)
- the rating (coarse enum) and free-form notes

Design rules
------------
- A review is a point-in-time record. Once created, it is never edited
  in place — corrections are written as a new review with a note
  referencing the previous one. This preserves the audit trail (§6).
- ``reviewed_by`` is SET_NULL so that removing a reviewer's account
  (a defunct user) doesn't erase the review from the reviewee's history.
- Overlapping periods for the same user are not blocked at the DB level
  (there is no strict rule against re-reviewing), but the service warns
  if the caller creates a review whose period intersects an existing
  one for the same user.
"""
from django.conf import settings
from django.db import models

from core.models import BaseModel
from hr.constants import PerformanceRating
from hr.managers.performance_review_manager import (
    ActivePerformanceReviewManager,
    AllPerformanceReviewManager,
)


class PerformanceReview(BaseModel):
    """
    A single performance review for one staff member over one period.

    Invariant: ``user`` and ``reviewed_by`` must be different people.
    Enforced in hr.services.performance_service, not at the DB level —
    the check requires actor context that a CheckConstraint cannot see.
    """

    # --- Who is being reviewed ----------------------------------------------
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="performance_reviews_received",
        on_delete=models.CASCADE,
        help_text="The staff member whose performance is being reviewed.",
    )

    # --- Who is reviewing ---------------------------------------------------
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="performance_reviews_given",
        null=True, blank=True,
        on_delete=models.SET_NULL,
        help_text="The reviewer. Typically the department head.",
    )

    # --- Period under review ------------------------------------------------
    period_start = models.DateField(db_index=True)
    period_end = models.DateField(db_index=True)

    # --- Verdict ------------------------------------------------------------
    rating = models.CharField(
        max_length=25,
        choices=PerformanceRating.choices,
        db_index=True,
    )
    notes = models.TextField(
        blank=True, default="",
        help_text="Free-form evaluation. The rating is the classification; "
                  "this is the reasoning.",
    )

    # --- Managers -----------------------------------------------------------
    objects = ActivePerformanceReviewManager()
    all_objects = AllPerformanceReviewManager()

    class Meta(BaseModel.Meta):
        ordering = ["-period_end", "user__first_name"]
        verbose_name = "Performance review"
        verbose_name_plural = "Performance reviews"
        indexes = [
            models.Index(fields=["user", "-period_end"]),
            models.Index(fields=["rating"]),
        ]
        constraints = [
            # Period end must be on or after start.
            models.CheckConstraint(
                condition=models.Q(period_end__gte=models.F("period_start")),
                name="performance_review_period_ordered",
            ),
        ]

    def __str__(self):
        return (
            f"{self.user} — {self.get_rating_display()} "
            f"({self.period_start} → {self.period_end})"
        )

    # --- Derived helpers ----------------------------------------------------

    @property
    def period_days(self):
        """Inclusive day count of the review period."""
        return (self.period_end - self.period_start).days + 1


__all__ = ["PerformanceReview"]