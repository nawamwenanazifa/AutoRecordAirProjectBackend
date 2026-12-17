"""
hr/api/serializers/performance_review_serializers.py
====================================================

Three serializers for PerformanceReview:
- List      — small payload
- Detail    — full payload, includes reviewer name
- Create    — input for POST /hr/performance-reviews/
"""
from rest_framework import serializers

from hr.models import PerformanceReview


class PerformanceReviewListSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.get_full_name", read_only=True)
    reviewed_by_name = serializers.CharField(
        source="reviewed_by.get_full_name", read_only=True,
    )
    rating_display = serializers.CharField(source="get_rating_display", read_only=True)

    class Meta:
        model = PerformanceReview
        fields = [
            "id", "user", "user_name",
            "reviewed_by", "reviewed_by_name",
            "period_start", "period_end", "period_days",
            "rating", "rating_display",
        ]


class PerformanceReviewDetailSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.get_full_name", read_only=True)
    reviewed_by_name = serializers.CharField(
        source="reviewed_by.get_full_name", read_only=True,
    )
    rating_display = serializers.CharField(source="get_rating_display", read_only=True)

    class Meta:
        model = PerformanceReview
        fields = [
            "id", "user", "user_name",
            "reviewed_by", "reviewed_by_name",
            "period_start", "period_end", "period_days",
            "rating", "rating_display", "notes",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class PerformanceReviewCreateSerializer(serializers.Serializer):
    """Input for create_review service. The service enforces that the
    reviewer is not the reviewed user."""
    user = serializers.IntegerField()
    reviewed_by = serializers.IntegerField(required=False)
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    rating = serializers.CharField()
    notes = serializers.CharField(required=False, allow_blank=True)