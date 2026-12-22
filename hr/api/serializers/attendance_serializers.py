"""
hr/api/serializers/attendance_serializers.py
============================================

Three serializers for Attendance:
- List      — small payload for list endpoints
- Detail    — full payload, includes recorded_by name
- Create    — input for POST /hr/attendance/
"""
from django.contrib.auth import get_user_model
from rest_framework import serializers

from hr.models import Attendance


class AttendanceListSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.get_full_name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Attendance
        fields = [
            "id", "user", "user_name", "date",
            "check_in", "check_out", "status", "status_display",
            "is_late", "away_minutes", "worked_minutes",
        ]


class AttendanceDetailSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.get_full_name", read_only=True)
    recorded_by_name = serializers.CharField(
        source="recorded_by.get_full_name", read_only=True,
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Attendance
        fields = [
            "id", "user", "user_name", "date",
            "check_in", "check_out", "status", "status_display",
            "is_late", "away_minutes", "worked_minutes", "notes",
            "recorded_by", "recorded_by_name",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "is_late", "away_minutes", "recorded_by", "created_at", "updated_at",
        ]


class AttendanceCreateSerializer(serializers.Serializer):
    """Input shape for the record_attendance service.

    The service does the real validation (duplicate-day check, is_late
    computation). This serializer only validates shape.
    """
    user = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.all())
    date = serializers.DateField()
    status = serializers.CharField(required=False)
    check_in = serializers.TimeField(required=False, allow_null=True)
    check_out = serializers.TimeField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)


class AttendanceUpdateSerializer(serializers.Serializer):
    """Input for the update_attendance service. All fields optional."""
    status = serializers.CharField(required=False)
    check_in = serializers.TimeField(required=False, allow_null=True)
    check_out = serializers.TimeField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)