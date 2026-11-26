from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Sum

from finance.services.reporting_service import FinancialReportingService
from finance.models import Expense


class CashbookView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        return Response(FinancialReportingService.get_cashbook_data())


class ClientLedgerView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request, client_id):
        return Response(FinancialReportingService.get_client_ledger(client_id))


class IncomeStatementView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        return Response(FinancialReportingService.get_income_statement())


class ExpenseSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        
        queryset = Expense.objects.filter(is_deleted=False)
        
        if start_date:
            queryset = queryset.filter(incurred_on__gte=start_date)
        if end_date:
            queryset = queryset.filter(incurred_on__lte=end_date)
            
        # Group by category and calculate total
        summary = queryset.values('category').annotate(total=Sum('amount')).order_by('-total')
        
        # Also return the grand total
        grand_total = queryset.aggregate(total=Sum('amount'))['total'] or 0
        
        return Response({
            "summary": summary,
            "grand_total": float(grand_total)
        })


class IncomeBreakdownView(APIView):
    permission_classes = [IsAuthenticated]
    
    def get(self, request):
        return Response({
            "by_method": FinancialReportingService.get_payment_method_breakdown(),
            "by_category": FinancialReportingService.get_product_category_breakdown()
        })