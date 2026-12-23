"""
requisitions/api/views/requisition_views.py
===========================================

The Requisition viewset — every workflow action lives here as a POST
action. No generic create path; `create` calls the service which
generates the reference number and applies duplicate detection.

Every action maps to exactly one service function. The service layer
enforces the state machine and the no-self-approval rule; the view
layer enforces "is this user allowed to call this action at all".
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.access import user_has_capability
from finance.services.requisition_ledger import running_budgets
from requisitions.api.filters import RequisitionFilter
from requisitions.api.permissions import (
    CanApproveRequisition,
    CanAuthorizePayment,
    CanCreateRequisition,
    CanExecutePayment,
    CanGiveExtraApproval,
    CanReviewRequisition,
    CanSetRequisitionRules,
)
from requisitions.api.serializers import (
    RequisitionActionBodySerializer,
    RequisitionBudgetSerializer,
    RequisitionCommentCreateSerializer,
    RequisitionCommentSerializer,
    RequisitionCreateSerializer,
    RequisitionDetailSerializer,
    RequisitionDocumentSerializer,
    RequisitionDocumentUploadSerializer,
    RequisitionListSerializer,
    RequisitionSettingsSerializer,
    RequisitionUpdateDraftSerializer,
)
from requisitions.models import Requisition
from requisitions.selectors import get_requisition, list_requisitions
from requisitions.services import (
    add_comment,
    attach_document,
    close_requisition,
    create_requisition,
    director_authorize,
    director_decline,
    execute_payment,
    extra_approve,
    finance_forward_to_station_manager,
    finance_receive,
    finance_return,
    finance_send_to_director,
    get_requisition_settings,
    set_extra_approval_amount,
    station_manager_approve,
    station_manager_decline,
    submit_requisition,
    update_draft,
)


class RequisitionViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only at the HTTP verb level. Every mutation goes through an
    explicit action that calls exactly one service function.
    """
    queryset = Requisition.objects.all()
    filterset_class = RequisitionFilter

    def get_queryset(self):
        qs = list_requisitions(filters=self.request.query_params)

        # A requester sees only their own unless they have
        # requisition.view_all (Finance, SM, Director, Admin, HR by default).
        user = self.request.user
        if not (
            user_has_capability(user, "requisition.view_all")
            or user_has_capability(user, "requisition.extra_approve")
        ):
            qs = qs.by_requester(user.pk)
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return RequisitionListSerializer
        if self.action == "create_requisition":
            return RequisitionCreateSerializer
        if self.action == "update_draft":
            return RequisitionUpdateDraftSerializer
        if self.action == "add_comment_action":
            return RequisitionCommentCreateSerializer
        if self.action == "attach_document_action":
            return RequisitionDocumentUploadSerializer
        if self.action in {
            "submit", "finance_receive_action",
            "finance_forward_to_sm", "finance_send_to_director", "finance_return_action",
            "sm_approve", "sm_decline",
            "director_authorize_action", "director_decline_action", "extra_approve_action",
            "execute_payment_action", "close",
        }:
            return RequisitionActionBodySerializer
        return RequisitionDetailSerializer

    def get_permissions(self):
        # Create / draft edit — create permission
        if self.action in {"create_requisition", "update_draft", "submit"}:
            return [CanCreateRequisition()]
        # Finance actions
        if self.action in {
            "finance_receive_action", "finance_forward_to_sm",
            "finance_send_to_director", "finance_return_action", "close",
        }:
            return [CanReviewRequisition()]
        # Station Manager actions
        if self.action in {"sm_approve", "sm_decline"}:
            return [CanApproveRequisition()]
        # Director actions
        if self.action in {"director_authorize_action", "director_decline_action"}:
            return [CanAuthorizePayment()]
        if self.action == "extra_approve_action":
            return [CanGiveExtraApproval()]
        # Accountant
        if self.action == "execute_payment_action":
            return [CanExecutePayment()]
        # Everything else (list, retrieve, comments, documents)
        return [IsAuthenticated()]

    # ---------------------------------------------------------------------
    # CREATE + EDIT DRAFT
    # ---------------------------------------------------------------------

    @action(detail=False, methods=["get"], url_path="budgets", pagination_class=None, filterset_class=None)
    def budgets(self, request):
        """GET /requisitions/budgets/ — budgets a requisition can be charged to."""
        rows = running_budgets().select_related("department")
        return Response(RequisitionBudgetSerializer(rows, many=True).data)

    @action(detail=False, methods=["post"], url_path="create")
    def create_requisition(self, request):
        """POST /requisitions/create/"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # The requester is always the signed-in user. Raising a
        # requisition in someone else's name would defeat the
        # no-self-approval rule and the audit trail (§5.A, §11).
        requester = request.user

        req = create_requisition(
            requester=requester,
            category=data["category"],
            description=data["description"],
            justification=data["justification"],
            amount=data["amount"],
            currency=data.get("currency", "UGX"),
            # Without one, no department budget would ever be checked.
            department_id=data.get("department", requester.department_id),
            exchange_rate=data.get("exchange_rate"),
            budget_line=data.get("budget_line", ""),
            budget_id=data.get("budget"),
            confirm_duplicate=data["confirm_duplicate"],
            payee=data.get("payee", ""),
            actor=request.user,
        )
        return Response(
            RequisitionDetailSerializer(req).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["patch"])
    def update_draft(self, request, pk=None):
        """PATCH /requisitions/{id}/update_draft/"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        # The service takes department_id; the API field is "department".
        if "department" in data:
            data["department_id"] = data.pop("department")
        if "budget" in data:
            data["budget_id"] = data.pop("budget")
        req = update_draft(
            requisition_id=pk,
            actor=request.user,
            **data,
        )
        return Response(RequisitionDetailSerializer(req).data)

    # ---------------------------------------------------------------------
    # WORKFLOW ACTIONS
    # ---------------------------------------------------------------------

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        """DRAFT → SUBMITTED. Only the requester may call this."""
        req = submit_requisition(requisition_id=pk, actor=request.user)
        return Response(RequisitionDetailSerializer(req).data)

    @action(detail=True, methods=["post"], url_path="finance_receive")
    def finance_receive_action(self, request, pk=None):
        """SUBMITTED → UNDER_FINANCE_REVIEW."""
        req = finance_receive(requisition_id=pk, actor=request.user)
        return Response(RequisitionDetailSerializer(req).data)

    @action(detail=True, methods=["post"], url_path="finance_forward_to_sm")
    def finance_forward_to_sm(self, request, pk=None):
        """UNDER_FINANCE_REVIEW → SENT_TO_STATION_MANAGER."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = finance_forward_to_station_manager(
            requisition_id=pk,
            actor=request.user,
            comment=serializer.validated_data.get("comment", ""),
            recommendation=serializer.validated_data.get("recommendation", ""),
        )
        return Response(RequisitionDetailSerializer(req).data)

    @action(detail=True, methods=["post"], url_path="finance_return")
    def finance_return_action(self, request, pk=None):
        """UNDER_FINANCE_REVIEW or declined → DRAFT, for the requester to correct."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = finance_return(
            requisition_id=pk, actor=request.user, reason=serializer.validated_data.get("reason", ""),
        )
        return Response(RequisitionDetailSerializer(req).data)

    @action(detail=True, methods=["post"], url_path="sm_approve")
    def sm_approve(self, request, pk=None):
        """SENT_TO_STATION_MANAGER → APPROVED_BY_STATION_MANAGER."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = station_manager_approve(
            requisition_id=pk,
            actor=request.user,
            comment=serializer.validated_data.get("comment", ""),
        )
        return Response(RequisitionDetailSerializer(req).data)

    @action(detail=True, methods=["post"], url_path="sm_decline")
    def sm_decline(self, request, pk=None):
        """SENT_TO_STATION_MANAGER → DECLINED_BY_STATION_MANAGER."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = station_manager_decline(
            requisition_id=pk,
            actor=request.user,
            reason=serializer.validated_data.get("reason", ""),
        )
        return Response(RequisitionDetailSerializer(req).data)

    @action(detail=True, methods=["post"], url_path="finance_send_to_director")
    def finance_send_to_director(self, request, pk=None):
        """APPROVED_BY_STATION_MANAGER → SENT_TO_DIRECTOR."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = finance_send_to_director(
            requisition_id=pk,
            actor=request.user,
            comment=serializer.validated_data.get("comment", ""),
        )
        return Response(RequisitionDetailSerializer(req).data)

    @action(detail=True, methods=["post"], url_path="director_authorize")
    def director_authorize_action(self, request, pk=None):
        """SENT_TO_DIRECTOR → AUTHORIZED. Unlocks payment."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = director_authorize(
            requisition_id=pk,
            actor=request.user,
            comment=serializer.validated_data.get("comment", ""),
        )
        return Response(RequisitionDetailSerializer(req).data)

    @action(detail=True, methods=["post"], url_path="extra_approve")
    def extra_approve_action(self, request, pk=None):
        """Second approval of a large amount, before the Director authorizes."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = extra_approve(
            requisition_id=pk,
            actor=request.user,
            comment=serializer.validated_data.get("comment", ""),
        )
        return Response(RequisitionDetailSerializer(req).data)

    @action(detail=True, methods=["post"], url_path="director_decline")
    def director_decline_action(self, request, pk=None):
        """SENT_TO_DIRECTOR → DECLINED_BY_DIRECTOR."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = director_decline(
            requisition_id=pk,
            actor=request.user,
            reason=serializer.validated_data.get("reason", ""),
        )
        return Response(RequisitionDetailSerializer(req).data)

    @action(detail=True, methods=["post"], url_path="execute_payment")
    def execute_payment_action(self, request, pk=None):
        """AUTHORIZED → PAYMENT_PROCESSED. Only Accountant. Only authorized."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = execute_payment(
            requisition_id=pk,
            actor=request.user,
            payment_reference=serializer.validated_data.get("payment_reference", ""),
            payment_method=serializer.validated_data.get("payment_method", ""),
        )
        return Response(RequisitionDetailSerializer(req).data)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        """PAYMENT_PROCESSED → CLOSED."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        req = close_requisition(
            requisition_id=pk,
            actor=request.user,
            comment=serializer.validated_data.get("comment", ""),
        )
        return Response(RequisitionDetailSerializer(req).data)

    # ---------------------------------------------------------------------
    # COMMENTS + DOCUMENTS
    # ---------------------------------------------------------------------

    @action(detail=True, methods=["post"], url_path="comment")
    def add_comment_action(self, request, pk=None):
        """POST /requisitions/{id}/comment/ — attach a comment."""
        self.get_object()  # 404 unless the caller can see this requisition
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = add_comment(
            requisition_id=pk,
            actor=request.user,
            body=serializer.validated_data["body"],
        )
        return Response(
            RequisitionCommentSerializer(comment).data,
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True, methods=["post"], url_path="attach_document",
        parser_classes=[MultiPartParser, FormParser],
    )
    def attach_document_action(self, request, pk=None):
        """POST /requisitions/{id}/attach_document/ — multipart upload."""
        self.get_object()  # 404 unless the caller can see this requisition
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        doc = attach_document(
            requisition_id=pk,
            actor=request.user,
            uploaded_file=serializer.validated_data["file"],
            description=serializer.validated_data.get("description", ""),
        )
        return Response(
            RequisitionDocumentSerializer(doc, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class RequisitionSettingsView(APIView):
    """GET: any signed-in staff member. PATCH: whoever may set the rule."""

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated()]
        return [CanSetRequisitionRules()]

    def get(self, request):
        return Response(RequisitionSettingsSerializer(get_requisition_settings()).data)

    def patch(self, request):
        serializer = RequisitionSettingsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        row = set_extra_approval_amount(
            actor=request.user, amount=serializer.validated_data["extra_approval_amount"],
        )
        return Response(RequisitionSettingsSerializer(row).data)
