"""
requisitions/api/serializers/requisition_serializers.py
=======================================================

Serializers for the Requisition resource.

- List          — small payload for list endpoints
- Detail        — full payload, includes the timeline (§6)
- Create        — input for create_requisition service
- ActionBody    — bodies for the workflow actions
- UpdateDraft   — input for update_draft service
"""
from rest_framework import serializers

from requisitions.api.serializers.comment_serializers import (
    RequisitionCommentSerializer,
)
from requisitions.api.serializers.document_serializers import (
    RequisitionDocumentSerializer,
)
from requisitions.api.serializers.status_change_serializers import (
    RequisitionStatusChangeSerializer,
)
from requisitions.models import Requisition


class RequisitionListSerializer(serializers.ModelSerializer):
    requester_name = serializers.CharField(
        source="requester.get_full_name", read_only=True,
    )
    department_name = serializers.CharField(
        source="department.name", read_only=True, default="",
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = Requisition
        fields = [
            "id", "requisition_number",
            "requester", "requester_name",
            "department", "department_name",
            "category", "category_display",
            "amount_requested", "currency", "payee",
            "status", "status_display",
            "created_at", "submitted_at",
        ]


class RequisitionDetailSerializer(serializers.ModelSerializer):
    requester_name = serializers.CharField(
        source="requester.get_full_name", read_only=True,
    )
    department_name = serializers.CharField(
        source="department.name", read_only=True, default="",
    )
    finance_reviewer_name = serializers.CharField(
        source="finance_reviewer.get_full_name", read_only=True,
    )
    station_manager_name = serializers.CharField(
        source="station_manager.get_full_name", read_only=True,
    )
    director_name = serializers.CharField(
        source="director.get_full_name", read_only=True,
    )
    payment_executed_by_name = serializers.CharField(
        source="payment_executed_by.get_full_name", read_only=True,
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)

    # --- Timeline (§6) ------------------------------------------------------
    comments = RequisitionCommentSerializer(many=True, read_only=True)
    status_history = RequisitionStatusChangeSerializer(many=True, read_only=True)
    documents = RequisitionDocumentSerializer(many=True, read_only=True)

    is_open = serializers.BooleanField(read_only=True)
    is_authorized = serializers.BooleanField(read_only=True)
    is_paid = serializers.BooleanField(read_only=True)

    class Meta:
        model = Requisition
        fields = [
            "id", "requisition_number",
            "requester", "requester_name",
            "department", "department_name",
            "category", "category_display",
            "description", "justification",
            "amount_requested", "currency",
            "payee", "budget_line",
            "status", "status_display",
            "submitted_at",
            "finance_reviewer", "finance_reviewer_name", "finance_reviewed_at",
            "station_manager", "station_manager_name", "sm_decided_at",
            "director", "director_name", "director_decided_at",
            "payment_executed_by", "payment_executed_by_name",
            "payment_processed_at", "payment_reference",
            "closed_at",
            "is_open", "is_authorized", "is_paid",
            "comments", "status_history", "documents",
            "created_at", "updated_at",
        ]
        read_only_fields = fields


class RequisitionCreateSerializer(serializers.Serializer):
    """Input for create_requisition service."""
    category = serializers.CharField()
    description = serializers.CharField()
    justification = serializers.CharField()
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    currency = serializers.CharField(required=False, default="UGX")
    department = serializers.UUIDField(required=False, allow_null=True)
    payee = serializers.CharField(required=False, allow_blank=True, max_length=200)
    budget_line = serializers.CharField(required=False, allow_blank=True)


class RequisitionUpdateDraftSerializer(serializers.Serializer):
    """Input for update_draft service. All fields optional."""
    category = serializers.CharField(required=False)
    description = serializers.CharField(required=False)
    justification = serializers.CharField(required=False)
    amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False,
    )
    department = serializers.UUIDField(required=False, allow_null=True)
    payee = serializers.CharField(required=False, allow_blank=True, max_length=200)
    budget_line = serializers.CharField(required=False, allow_blank=True)


class RequisitionActionBodySerializer(serializers.Serializer):
    """Body for the workflow action endpoints.

    - submit / finance-receive / finance-forward-to-sm /
      finance-send-to-director / director-authorize / sm-approve:
        `comment` optional
    - sm-decline / director-decline:
        `reason` required
    - execute-payment:
        `payment_reference` required
    - close:
        `comment` optional
    """
    comment = serializers.CharField(required=False, allow_blank=True)
    reason = serializers.CharField(required=False, allow_blank=True)
    payment_reference = serializers.CharField(required=False, allow_blank=True)