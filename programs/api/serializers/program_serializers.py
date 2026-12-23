"""programs/api/serializers/program_serializers.py"""
from rest_framework import serializers

from core.access import user_has_capability
from core.constants.choices import ApprovalStatus
from programs.models import Program


class HidePriceMixin:
    """Prices are for staff who see every program, not for its presenter."""

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if request is not None and not user_has_capability(request.user, "program.view_all"):
            data["amount"] = None
        return data


class ProgramListSerializer(HidePriceMixin, serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    approval_status_display = serializers.CharField(
        source="get_approval_status_display", read_only=True,
    )
    department_name = serializers.CharField(source="department.name", read_only=True, default="")
    producer_name = serializers.CharField(source="producer.get_full_name", read_only=True)
    presenter_name = serializers.CharField(source="presenter.get_full_name", read_only=True)

    class Meta:
        model = Program
        fields = [
            "id", "name", "category", "category_name",
            "department", "department_name",
            "frequency", "amount", "duration_minutes",
            "approval_status", "approval_status_display",
            "producer", "producer_name",
            "presenter", "presenter_name",
            "created_at",
        ]


class ProgramDetailSerializer(HidePriceMixin, serializers.ModelSerializer):
    payment_confirmed = serializers.BooleanField(read_only=True)
    director_approved = serializers.SerializerMethodField()
    is_cleared = serializers.BooleanField(read_only=True)
    clearance_status = serializers.SerializerMethodField()
    category_name = serializers.CharField(source="category.name", read_only=True)
    approved_by_name = serializers.CharField(
        source="approved_by.get_full_name", read_only=True,
    )
    approval_status_display = serializers.CharField(
        source="get_approval_status_display", read_only=True,
    )
    department_name = serializers.CharField(source="department.name", read_only=True, default="")
    producer_name = serializers.CharField(source="producer.get_full_name", read_only=True)
    presenter_name = serializers.CharField(source="presenter.get_full_name", read_only=True)

    class Meta:
        model = Program
        fields = [
            "id", "name",
            "category", "category_name",
            "department", "department_name",
            "frequency", "amount", "duration_minutes",
            "description",
            "payment_confirmed", "director_approved", "is_cleared",
            "clearance_status",
            "approval_status", "approval_status_display",
            "approved_by", "approved_by_name", "approved_at",
            "rejection_reason",
            "producer", "producer_name",
            "presenter", "presenter_name",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id",
            "payment_confirmed", "director_approved", "is_cleared",
            "clearance_status",
            "approval_status", "approved_by", "approved_at", "rejection_reason",
            "created_at", "updated_at",
        ]

    def get_director_approved(self, obj):
        return obj.approval_status == ApprovalStatus.APPROVED

    def get_clearance_status(self, obj):
        if obj.is_cleared:
            return "cleared"
        if not obj.payment_confirmed:
            return "pending_payment"
        if obj.approval_status == ApprovalStatus.APPROVED:
            return "pending_clearance"
        return "pending_approval"

    def create(self, validated_data):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            validated_data["created_by"] = request.user
            validated_data["updated_by"] = request.user
        return super().create(validated_data)

    def update(self, instance, validated_data):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            validated_data["updated_by"] = request.user
        return super().update(instance, validated_data)


class ProgramApprovalActionSerializer(serializers.Serializer):
    """Body for approve / reject actions."""
    comment = serializers.CharField(required=False, allow_blank=True)
    reason = serializers.CharField(required=False, allow_blank=True)
