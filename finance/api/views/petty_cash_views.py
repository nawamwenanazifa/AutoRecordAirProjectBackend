from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.services.audit import record_audit_log
from finance.api.permissions import CanAuthorizeFinance, CanRecordFinance, CanViewFinance
from finance.api.serializers.petty_cash_serializers import (
    PettyCashFundSerializer,
    PettyCashTransactionSerializer,
)
from finance.models import PettyCashFund, PettyCashTransaction


def _amount(raw):
    try:
        value = Decimal(str(raw))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return value if value > 0 else None


class PettyCashFundViewSet(viewsets.ModelViewSet):
    queryset = PettyCashFund.objects.all()
    serializer_class = PettyCashFundSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        # Creating a fund and topping it up moves station money: authorizers only.
        if self.action in {"create", "partial_update", "replenish"}:
            return [CanAuthorizeFinance()]
        if self.action == "add_expense":
            return [CanRecordFinance()]
        return [CanViewFinance()]

    def perform_create(self, serializer):
        float_amt = serializer.validated_data.get("float_amount", 0)
        fund = serializer.save(balance=float_amt)
        record_audit_log(
            actor=self.request.user, action="petty_cash.fund_created",
            entity="finance.PettyCashFund", entity_id=fund.pk,
            extra={"float_amount": float_amt},
        )

    @action(detail=True, methods=["post"])
    def add_expense(self, request, pk=None):
        amount = _amount(request.data.get("amount"))
        if amount is None:
            return Response({"error": "Enter an amount greater than zero."}, status=status.HTTP_400_BAD_REQUEST)
        serializer = PettyCashTransactionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            fund = PettyCashFund.objects.select_for_update().get(pk=self.get_object().pk)
            if amount > fund.balance:
                return Response({"error": "Insufficient petty cash balance."}, status=status.HTTP_400_BAD_REQUEST)
            txn = serializer.save(fund=fund, amount=amount, is_replenishment=False)
            fund.balance -= amount
            fund.save(update_fields=["balance", "updated_at"])
            record_audit_log(
                actor=request.user, action="petty_cash.expense", entity="finance.PettyCashFund",
                entity_id=fund.pk,
                extra={"transaction_id": txn.pk, "amount": amount, "balance": fund.balance},
            )
        return Response(PettyCashFundSerializer(fund).data)

    @action(detail=True, methods=["post"])
    def replenish(self, request, pk=None):
        amount = _amount(request.data.get("amount"))
        if amount is None:
            return Response({"error": "Enter an amount greater than zero."}, status=status.HTTP_400_BAD_REQUEST)
        with transaction.atomic():
            fund = PettyCashFund.objects.select_for_update().get(pk=self.get_object().pk)
            txn = PettyCashTransaction.objects.create(
                fund=fund,
                date=request.data.get("date") or timezone.localdate(),
                amount=amount,
                description=f"Replenishment: {request.data.get('description', '')}",
                is_replenishment=True,
            )
            fund.balance += amount
            fund.save(update_fields=["balance", "updated_at"])
            record_audit_log(
                actor=request.user, action="petty_cash.replenished", entity="finance.PettyCashFund",
                entity_id=fund.pk,
                extra={"transaction_id": txn.pk, "amount": amount, "balance": fund.balance},
            )
        return Response(PettyCashFundSerializer(fund).data)
