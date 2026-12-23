"""
finance/api/views/expense_views.py
==================================

Expense endpoints.
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from finance.api.filters import ExpenseFilter
from finance.api.permissions import CanRecordFinance, CanViewFinance
from finance.api.serializers import (
    ExpenseCreateSerializer,
    ExpenseDetailSerializer,
    ExpenseListSerializer,
    ExpenseUpdateSerializer,
)
from finance.models import Expense
from finance.selectors import list_expenses
from finance.services import record_expense, update_expense


class ExpenseViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Expense.objects.all()
    filterset_class = ExpenseFilter

    def get_queryset(self):
        return list_expenses(filters=self.request.query_params)

    def get_serializer_class(self):
        if self.action == "list":
            return ExpenseListSerializer
        if self.action == "record":
            return ExpenseCreateSerializer
        if self.action == "edit":
            return ExpenseUpdateSerializer
        return ExpenseDetailSerializer

    def get_permissions(self):
        if self.action in {"record", "edit"}:
            return [CanRecordFinance()]
        return [CanViewFinance()]

    @action(detail=False, methods=["post"])
    def record(self, request):
        """POST /finance/expenses/record/ — log an expense."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        expense = record_expense(
            category=data["category"],
            description=data["description"],
            paid_to=data["paid_to"],
            amount=data["amount"],
            currency=data.get("currency", "UGX"),
            exchange_rate=data.get("exchange_rate"),
            incurred_on=data["incurred_on"],
            department_id=data.get("department"),
            payment_method=data.get("payment_method", ""),
            actor=request.user,
        )
        return Response(
            ExpenseDetailSerializer(expense).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["patch"])
    def edit(self, request, pk=None):
        """PATCH /finance/expenses/{id}/edit/ — update an expense."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        changes = dict(serializer.validated_data)
        if "department" in changes:
            changes["department_id"] = changes.pop("department")
        expense = update_expense(expense_id=pk, actor=request.user, **changes)
        return Response(ExpenseDetailSerializer(expense).data)