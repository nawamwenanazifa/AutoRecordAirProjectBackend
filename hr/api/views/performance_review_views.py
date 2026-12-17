"""
hr/api/views/performance_review_views.py
========================================

Performance review endpoints.

Read-only at the HTTP-verb level, plus a `write` action that calls
the service. No update, no delete — reviews are immutable by design
(see the model docstring).

Row visibility:
    - Full-HR roles: see all reviews.
    - Everyone else: sees only their own.
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import User
from hr.api.filters import PerformanceReviewFilter
from hr.api.permissions import CanCreatePerformanceReview
from hr.api.serializers import (
    PerformanceReviewCreateSerializer,
    PerformanceReviewDetailSerializer,
    PerformanceReviewListSerializer,
)
from hr.models import PerformanceReview
from hr.selectors import list_reviews
from hr.services import create_review

from hr.api.views.attendance_views import _has_full_hr_visibility


class PerformanceReviewViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = PerformanceReview.objects.all()
    permission_classes = [IsAuthenticated]
    filterset_class = PerformanceReviewFilter

    def get_queryset(self):
        qs = list_reviews(filters=self.request.query_params)
        if not _has_full_hr_visibility(self.request.user):
            qs = qs.for_user(self.request.user.pk)
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return PerformanceReviewListSerializer
        if self.action == "write":
            return PerformanceReviewCreateSerializer
        return PerformanceReviewDetailSerializer

    def get_permissions(self):
        if self.action == "write":
            return [CanCreatePerformanceReview()]
        return [IsAuthenticated()]

    @action(detail=False, methods=["post"])
    def write(self, request):
        """POST /hr/performance-reviews/write/ — file a review."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        reviewed_user = User.objects.get(pk=data["user"])
        reviewer = User.objects.get(pk=data.get("reviewed_by") or request.user.pk)

        review = create_review(
            user=reviewed_user,
            reviewed_by=reviewer,
            period_start=data["period_start"],
            period_end=data["period_end"],
            rating=data["rating"],
            notes=data.get("notes", ""),
            actor=request.user,
        )
        return Response(
            PerformanceReviewDetailSerializer(review).data,
            status=status.HTTP_201_CREATED,
        )