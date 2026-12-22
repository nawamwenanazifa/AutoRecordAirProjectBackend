from rest_framework.views import APIView
from rest_framework.response import Response
from django.shortcuts import get_object_or_404

from clients.models import Client
from finance.api.permissions import CanViewFinanceReports, CanViewInvoices
from django.db.models import Sum

from core.utils.periods import parse_period
from finance.services.reporting_service import FinancialReportingService
from finance.models import Expense


class CashbookView(APIView):
    permission_classes = [CanViewFinanceReports]
    
    def get(self, request):
        return Response(FinancialReportingService.get_cashbook_data())


class ClientLedgerView(APIView):
    # The front desk also needs a client's statement (§2.A transaction history).
    permission_classes = [CanViewInvoices]

    def get(self, request, client_id):
        get_object_or_404(Client, pk=client_id)
        return Response(FinancialReportingService.get_client_ledger(client_id))


class IncomeStatementView(APIView):
    permission_classes = [CanViewFinanceReports]
    
    def get(self, request):
        start, end = parse_period(request)
        return Response(FinancialReportingService.get_income_statement(start=start, end=end))


class ExpenseSummaryView(APIView):
    permission_classes = [CanViewFinanceReports]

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
    permission_classes = [CanViewFinanceReports]
    
    def get(self, request):
        return Response({
            "by_method": FinancialReportingService.get_payment_method_breakdown(),
            "by_category": FinancialReportingService.get_product_category_breakdown()
        })