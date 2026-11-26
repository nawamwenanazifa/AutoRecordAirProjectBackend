from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import permissions
from django.db.models import Sum
from django.db.models.functions import TruncDate

from finance.models import Payment, Invoice, Expense
from clients.models import Client

class FinancialReportsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        # 1. Payment Methods Breakdown (Using 'method' and 'is_deleted')
        try:
            raw_methods = Payment.objects.filter(is_deleted=False).values('method').annotate(total=Sum('amount')).order_by('-total')
        except Exception:
            raw_methods = []

        payment_methods = []
        for item in raw_methods:
            method_name = item.get('method') or "Unknown"
            payment_methods.append({"payment_method": method_name, "total": item.get('total', 0)})

        # 2. Revenue by Program
        revenue_by_program = []
        try:
            revenue_by_program = list(Invoice.objects.filter(is_deleted=False).values('program__title').annotate(total=Sum('total_amount')).order_by('-total'))
        except Exception:
            try:
                revenue_by_program = list(Invoice.objects.filter(is_deleted=False).values('program__title').annotate(total=Sum('amount')).order_by('-total'))
            except Exception:
                pass

        # 3. Daily Cash Report
        daily_cash = []
        try:
            daily_cash = list(Payment.objects.filter(is_deleted=False).annotate(date=TruncDate('received_at')).values('date').annotate(total=Sum('amount')).order_by('-date')[:30])
        except Exception:
            pass

        # 4. Client Outstanding Balances
        outstanding_balances = []
        clients = Client.objects.all()
        for client in clients:
            try:
                invoiced = Invoice.objects.filter(client=client, is_deleted=False).aggregate(total=Sum('total_amount'))['total'] or 0
            except Exception:
                try:
                    invoiced = Invoice.objects.filter(client=client, is_deleted=False).aggregate(total=Sum('amount'))['total'] or 0
                except Exception:
                    invoiced = 0

            try:
                paid = Payment.objects.filter(invoice__client=client, is_deleted=False).aggregate(total=Sum('amount'))['total'] or 0
            except Exception:
                paid = 0
                    
            balance = float(invoiced) - float(paid)
            
            if balance > 0:
                outstanding_balances.append({
                    "client_name": getattr(client, 'display_name', getattr(client, 'name', 'Unknown')),
                    "client_code": getattr(client, 'client_code', 'N/A'),
                    "total_invoiced": float(invoiced),
                    "total_paid": float(paid),
                    "balance": balance
                })
        outstanding_balances.sort(key=lambda x: x['balance'], reverse=True)

        # 5. Cash Flow Summary
        total_inflow = 0
        total_outflow = 0
        
        try:
            total_inflow = Payment.objects.filter(is_deleted=False).aggregate(total=Sum('amount'))['total'] or 0
        except Exception:
            pass

        try:
            total_outflow = Expense.objects.filter(is_deleted=False).aggregate(total=Sum('amount'))['total'] or 0
        except Exception:
            pass
            
        cash_flow = {
            "total_inflow": float(total_inflow),
            "total_outflow": float(total_outflow),
            "net_cash_flow": float(total_inflow) - float(total_outflow)
        }

        return Response({
            "payment_methods": payment_methods,
            "revenue_by_program": revenue_by_program,
            "daily_cash": daily_cash,
            "outstanding_balances": outstanding_balances,
            "cash_flow": cash_flow
        })
