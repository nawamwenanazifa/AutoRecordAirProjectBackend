"""
hr/managers/performance_review_manager.py
=========================================

Active and All-Objects managers for PerformanceReview.
"""
from core.models import ActiveManager, AllObjectsManager
from hr.querysets.performance_review_qs import PerformanceReviewQuerySet


class ActivePerformanceReviewManager(ActiveManager.from_queryset(PerformanceReviewQuerySet)):
    """Default manager — hides soft-deleted rows."""


class AllPerformanceReviewManager(AllObjectsManager.from_queryset(PerformanceReviewQuerySet)):
    """Unfiltered manager — includes soft-deleted rows. Admin/audit only."""