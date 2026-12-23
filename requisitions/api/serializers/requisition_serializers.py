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
from core.constants.choices import PaymentMethod
from core.utils.money import FOREIGN_FIELDS, ForeignAmountSerializer
from finance.services.requisition_ledger import budget_remaining, budgets_for
from requisitions.constants import FinanceRecommendation, RequisitionStatus
from requisitions.models import Requisition, RequisitionSettings
from requisitions.selectors.requisition_selectors import usual_approval_days
from requisitions.services import get_requisition_settings, needs_extra_approval

# Who has to act next (§6 "Current department handling it").
HANDLED_BY = {
    RequisitionStatus.DRAFT: "Requester",
    RequisitionStatus.SUBMITTED: "Finance",
    RequisitionStatus.UNDER_FINANCE_REVIEW: "Finance",
    RequisitionStatus.SENT_TO_STATION_MANAGER: "Station Manager",
    RequisitionStatus.DECLINED_BY_STATION_MANAGER: "Finance",
    RequisitionStatus.APPROVED_BY_STATION_MANAGER: "Finance",
    RequisitionStatus.SENT_TO_DIRECTOR: "Director",
    RequisitionStatus.DECLINED_BY_DIRECTOR: "Finance",
    RequisitionStatus.AUTHORIZED: "Accountant",
    RequisitionStatus.PAYMENT_PROCESSED: "Finance",
}


def with_whom(requisition, settings):
    if (
        requisition.status == RequisitionStatus.SENT_TO_DIRECTOR
        and requisition.extra_approved_at is None and needs_extra_approval(requisition, settings)
    ):
        return "Extra approver"
    return HANDLED_BY.get(requisition.status, "")


class RequisitionListSerializer(serializers.ModelSerializer):
    requester_name = serializers.CharField(
        source="requester.get_full_name", read_only=True,
    )
    department_name = serializers.CharField(
        source="department.name", read_only=True, default="",
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    with_whom = serializers.SerializerMethodField()

    def get_with_whom(self, obj):
        # One settings query for the whole page of rows.
        if "requisition_settings" not in self.context:
            self.context["requisition_settings"] = get_requisition_settings()
        return with_whom(obj, self.context["requisition_settings"])

    class Meta:
        model = Requisition
        fields = [
            "id", "requisition_number",
            "requester", "requester_name",
            "department", "department_name",
            "category", "category_display",
            "description", "amount_requested", "currency", "payee",
            "status", "status_display", "with_whom",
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
    extra_approver_name = serializers.CharField(
        source="extra_approver.get_full_name", read_only=True,
    )
    with_whom = serializers.SerializerMethodField()
    needs_extra_approval = serializers.SerializerMethodField()
    usual_approval_days = serializers.SerializerMethodField()
    budget_check = serializers.SerializerMethodField()
    finance_recommendation_display = serializers.CharField(
        source="get_finance_recommendation_display", read_only=True,
    )
    payment_method_display = serializers.CharField(source="get_payment_method_display", read_only=True)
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
            "amount_requested", "currency", *FOREIGN_FIELDS,
            "payee", "budget", "budget_line", "budget_check",
            "finance_recommendation", "finance_recommendation_display",
            "status", "status_display",
            "submitted_at",
            "finance_reviewer", "finance_reviewer_name", "finance_reviewed_at",
            "station_manager", "station_manager_name", "sm_decided_at",
            "extra_approver", "extra_approver_name", "extra_approved_at", "needs_extra_approval",
            "director", "director_name", "director_decided_at",
            "payment_executed_by", "payment_executed_by_name",
            "payment_processed_at", "payment_reference", "payment_method", "payment_method_display",
            "closed_at", "with_whom", "usual_approval_days",
            "is_open", "is_authorized", "is_paid",
            "comments", "status_history", "documents",
            "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_budget_check(self, obj):
        """For the reviewers, until it is authorized: which budgets it has to
        fit in, and whether it does. None once that is settled."""
        if obj.status in {
            RequisitionStatus.DRAFT, RequisitionStatus.AUTHORIZED,
            RequisitionStatus.PAYMENT_PROCESSED, RequisitionStatus.CLOSED,
        }:
            return None
        return [
            {
                "name": budget.name,
                "fits": obj.amount_requested <= budget_remaining(budget, exclude_requisition_pk=obj.pk),
            }
            for budget in budgets_for(obj)
        ]

    def get_needs_extra_approval(self, obj):
        return needs_extra_approval(obj)

    def get_with_whom(self, obj):
        return with_whom(obj, get_requisition_settings())

    def get_usual_approval_days(self, obj):
        return usual_approval_days()


class RequisitionSettingsSerializer(serializers.ModelSerializer):
    updated_by_name = serializers.CharField(source="updated_by.get_full_name", read_only=True)

    class Meta:
        model = RequisitionSettings
        fields = ["extra_approval_amount", "updated_at", "updated_by_name"]
        read_only_fields = ["updated_at"]
        extra_kwargs = {"extra_approval_amount": {"min_value": 1, "required": True}}


class RequisitionCreateSerializer(ForeignAmountSerializer):
    """Input for create_requisition service."""
    category = serializers.CharField()
    description = serializers.CharField()
    justification = serializers.CharField()
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    department = serializers.UUIDField(required=False, allow_null=True)
    payee = serializers.CharField(required=False, allow_blank=True, max_length=200)
    budget_line = serializers.CharField(required=False, allow_blank=True)
    budget = serializers.UUIDField(required=False, allow_null=True)
    confirm_duplicate = serializers.BooleanField(required=False, default=False)


class RequisitionBudgetSerializer(serializers.Serializer):
    """A budget a requester can choose. Shows no amounts."""
    id = serializers.UUIDField()
    name = serializers.CharField()
    department = serializers.UUIDField(source="department_id")
    department_name = serializers.CharField(source="department.name", default="")


class RequisitionUpdateDraftSerializer(ForeignAmountSerializer):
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
    budget = serializers.UUIDField(required=False, allow_null=True)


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
    payment_reference = serializers.CharField(required=False, allow_blank=True, max_length=64)
    recommendation = serializers.ChoiceField(choices=FinanceRecommendation.choices, required=False)
    payment_method = serializers.ChoiceField(choices=PaymentMethod.choices, required=False)