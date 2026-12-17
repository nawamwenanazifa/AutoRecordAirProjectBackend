"""
hr/api/serializers/leave_serializers.py
=======================================

Four serializers for Leave:
- List      — small payload for list endpoints
- Detail    — full payload, includes user/decider names
- Create    — input for POST /hr/leaves/
- DecisionAction — body for approve/reject/cancel actions
"""
from rest_framework import serializers

from hr.models import Leave


class LeaveListSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.get_full_name", read_only=True)
    leave_type_display = serializers.CharField(
        source="get_leave_type_display", read_only=True,
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Leave
        fields = [
            "id", "user", "user_name",
            "leave_type", "leave_type_display",
            "start_date", "end_date", "duration_days",
            "reason",
            "status", "status_display",
            "decided_by_name",
            "created_at",
        ]

    decided_by_name = serializers.CharField(source="decided_by.get_full_name", read_only=True, default=None)


class LeaveDetailSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.get_full_name", read_only=True)
    decided_by_name = serializers.CharField(
        source="decided_by.get_full_name", read_only=True,
    )
    cancelled_by_name = serializers.CharField(
        source="cancelled_by.get_full_name", read_only=True,
    )
    leave_type_display = serializers.CharField(
        source="get_leave_type_display", read_only=True,
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Leave
        fields = [
            "id", "user", "user_name",
            "leave_type", "leave_type_display",
            "start_date", "end_date", "duration_days",
            "reason",
            "status", "status_display",
            "decided_by", "decided_by_name", "decided_at", "decision_reason",
            "cancelled_by", "cancelled_by_name", "cancelled_at", "cancelled_reason",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "status", "decided_by", "decided_at", "decision_reason",
            "cancelled_by", "cancelled_at", "cancelled_reason",
            "created_at", "updated_at",
        ]


class LeaveCreateSerializer(serializers.Serializer):
    """Input for create_leave_request service. The service validates
    date ordering, overlap, and the non-empty reason."""
    leave_type = serializers.CharField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    reason = serializers.CharField()


class LeaveDecisionActionSerializer(serializers.Serializer):
    """Body for approve / reject / cancel actions."""
    reason = serializers.CharField(required=False, allow_blank=True)