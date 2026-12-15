from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from finance.models import PettyCashFund, PettyCashTransaction
from finance.api.serializers.petty_cash_serializers import PettyCashFundSerializer, PettyCashTransactionSerializer

class PettyCashFundViewSet(viewsets.ModelViewSet):
    queryset = PettyCashFund.objects.all()
    serializer_class = PettyCashFundSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        # When creating a fund, balance equals float_amount initially
        float_amt = serializer.validated_data.get("float_amount", 0)
        serializer.save(balance=float_amt)

    @action(detail=True, methods=["post"])
    def add_expense(self, request, pk=None):
        fund = self.get_object()
        amount = float(request.data.get("amount", 0))
        
        if amount > fund.balance:
            return Response({"error": "Insufficient petty cash balance."}, status=status.HTTP_400_BAD_REQUEST)

        serializer = PettyCashTransactionSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(fund=fund, is_replenishment=False)
            fund.balance -= amount
            fund.save()
            return Response(PettyCashFundSerializer(fund).data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=["post"])
    def replenish(self, request, pk=None):
        fund = self.get_object()
        amount = float(request.data.get("amount", 0))
        
        # Create the replenishment record
        PettyCashTransaction.objects.create(
            fund=fund,
            date=request.data.get("date"),
            amount=amount,
            description=f"Replenishment: {request.data.get('description', '')}",
            is_replenishment=True
        )
        
        fund.balance += amount
        fund.save()
        return Response(PettyCashFundSerializer(fund).data)