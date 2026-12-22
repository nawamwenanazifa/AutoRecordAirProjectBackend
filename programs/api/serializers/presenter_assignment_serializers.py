"""programs/api/serializers/presenter_assignment_serializers.py"""
from rest_framework import serializers

from accounts.models import User
from programs.models import PresenterAssignment


class PresenterAssignmentSerializer(serializers.ModelSerializer):
    presenter_name = serializers.CharField(
        source="presenter.get_full_name", read_only=True,
    )
    program_name = serializers.CharField(source="program.name", read_only=True)

    class Meta:
        model = PresenterAssignment
        fields = [
            "id", "program", "program_name",
            "presenter", "presenter_name",
            "is_primary", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class PresenterAssignmentCreateSerializer(serializers.Serializer):
    """Input for assign_presenter service."""
    program = serializers.UUIDField()
    presenter = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(is_active_staff=True),
    )
    is_primary = serializers.BooleanField(required=False, default=False)