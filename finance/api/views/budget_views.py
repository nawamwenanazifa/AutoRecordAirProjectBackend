"""
finance/api/views/budget_views.py
=================================

Budget endpoints. The approval chain is DRAFT → APPROVED → CLOSED.
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import Department
from finance.api.filters import BudgetFilter
from finance.api.permissions import CanConfirmPayment, CanRecordFinance, CanViewFinance
from finance.api.serializers import (
    BudgetCreateSerializer,
    BudgetDetailSerializer,
    BudgetListSerializer,
)
from finance.models import Budget
from finance.selectors import list_budgets
from finance.services import approve_budget, close_budget, create_budget


class BudgetViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Budget.objects.all()
    filterset_class = BudgetFilter

    def get_queryset(self):
        return list_budgets(filters=self.request.query_params)

    def get_serializer_class(self):
        if self.action == "list":
            return BudgetListSerializer
        if self.action == "create_budget":
            return BudgetCreateSerializer
        return BudgetDetailSerializer

    def get_permissions(self):
        if self.action == "create_budget":
            return [CanRecordFinance()]
        if self.action in {"approve", "close"}:
            return [CanConfirmPayment()]
        return [CanViewFinance()]

    @action(detail=False, methods=["post"], url_path="create")
    def create_budget(self, request):
        """POST /finance/budgets/create/ — create a DRAFT budget."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        department = None
        if data.get("department"):
            department = Department.objects.get(pk=data["department"])

        budget = create_budget(
            name=data["name"],
            amount=data["amount"],
            currency=data.get("currency", "UGX"),
            period_start=data["period_start"],
            period_end=data["period_end"],
            department=department,
            notes=data.get("notes", ""),
            actor=request.user,
        )
        return Response(
            BudgetDetailSerializer(budget).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        budget = approve_budget(budget_id=pk, actor=request.user)
        return Response(BudgetDetailSerializer(budget).data)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        budget = close_budget(budget_id=pk, actor=request.user)
        return Response(BudgetDetailSerializer(budget).data)