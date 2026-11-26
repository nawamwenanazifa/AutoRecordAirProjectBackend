"""
hr/selectors/performance_review_selectors.py
============================================

Read-side helpers for PerformanceReview.
"""
from hr.models import PerformanceReview


def list_reviews(*, filters=None):
    """Return a filtered, eager-loaded PerformanceReview queryset.

    Accepted filter keys:
        user         — reviewed user's UUID
        reviewed_by  — reviewer's UUID
        rating       — PerformanceRating value
        start        — inclusive lower bound on period_end
        end          — inclusive upper bound on period_start
    """
    qs = PerformanceReview.objects.select_related("user", "reviewed_by")

    if not filters:
        return qs

    if user := filters.get("user"):
        qs = qs.for_user(user)
    if reviewer := filters.get("reviewed_by"):
        qs = qs.by_reviewer(reviewer)
    if rating := filters.get("rating"):
        qs = qs.with_rating(rating)
    if start := filters.get("start"):
        qs = qs.filter(period_end__gte=start)
    if end := filters.get("end"):
        qs = qs.filter(period_start__lte=end)

    return qs


def get_review(*, review_id):
    return (
        PerformanceReview.objects
        .select_related("user", "reviewed_by")
        .filter(pk=review_id)
        .first()
    )


def latest_for_user(*, user_id):
    """Most recent review for a user, or None."""
    return PerformanceReview.objects.latest_for_user(user_id)