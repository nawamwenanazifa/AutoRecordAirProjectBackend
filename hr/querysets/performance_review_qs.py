"""
hr/querysets/performance_review_qs.py
=====================================

Query helpers for PerformanceReview.
"""
from core.models import SoftDeleteQuerySet
from hr.constants import PerformanceRating


class PerformanceReviewQuerySet(SoftDeleteQuerySet):

    # --- By user ------------------------------------------------------------

    def for_user(self, user_id):
        return self.filter(user_id=user_id)

    def by_reviewer(self, reviewer_id):
        return self.filter(reviewed_by_id=reviewer_id)

    # --- By rating ----------------------------------------------------------

    def with_rating(self, rating):
        return self.filter(rating=rating)

    def at_or_above(self, ratings):
        """Ratings is an iterable of PerformanceRating values."""
        return self.filter(rating__in=list(ratings))

    # --- By period ----------------------------------------------------------

    def in_period(self, start, end):
        """Reviews whose period intersects [start, end]."""
        return self.filter(period_start__lte=end, period_end__gte=start)

    def latest_for_user(self, user_id):
        """Most recent review for a user, or None."""
        return (
            self.for_user(user_id)
            .order_by("-period_end")
            .first()
        )

    # --- Overlap ------------------------------------------------------------

    def overlapping_period(self, *, user_id, start, end, exclude_pk=None):
        """Reviews for a user whose period intersects [start, end]."""
        qs = self.filter(
            user_id=user_id,
            period_start__lte=end,
            period_end__gte=start,
        )
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        return qs