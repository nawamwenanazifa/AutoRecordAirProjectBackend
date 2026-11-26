from django.db.models import Sum, Q
from django.utils import timezone
from decimal import Decimal
from finance.models import Payment, Expense, Invoice, PurchaseOrder
from clients.models import Client

class FinancialReportingService:
    
    @staticmethod
    def get_cashbook_data():
        """Generates a 3-Column Cashbook (Cash, Bank/MoMo, Discount)."""
        payments = Payment.objects.filter(confirmed_at__isnull=False)
        expenses = Expense.objects.all()
        
        # We will aggregate by date for the frontend
        transactions = []
        
        for p in payments:
            # Simple logic: Mobile money -> Bank, Cash -> Cash
            cash_amount = float(p.amount) if p.method == "cash" else 0
            bank_amount = float(p.amount) if p.method in ["bank_transfer", "mobile_money", "cheque"] else 0
            
            transactions.append({
                "date": p.received_at.date(),
                "description": f"Payment: {p.invoice.client.display_name} ({p.invoice.reference_number})",
                "reference": p.reference_number,
                "cash_in": cash_amount,
                "bank_in": bank_amount,
                "cash_out": 0,
                "bank_out": 0,
                "type": "receipt"
            })
            
        for e in expenses:
            # Assume all expenses are paid via bank or cash
            cash_amount = float(e.amount) if e.category == "utilities" else 0
            bank_amount = float(e.amount) if e.category != "utilities" else 0
            
            transactions.append({
                "date": e.incurred_on,
                "description": f"Expense: {e.description}",
                "reference": e.reference_number,
                "cash_in": 0,
                "bank_in": 0,
                "cash_out": cash_amount,
                "bank_out": bank_amount,
                "type": "payment"
            })
            
        # Sort by date
        transactions.sort(key=lambda x: x["date"])
        return transactions

    @staticmethod
    def get_client_ledger(client_id):
        """Generates a statement of account for a specific client."""
        client = Client.objects.get(id=client_id)
        invoices = Invoice.objects.filter(client=client).order_by("issued_at")
        payments = Payment.objects.filter(invoice__client=client, confirmed_at__isnull=False).order_by("received_at")
        
        ledger = []
        
        for inv in invoices:
            ledger.append({
                "date": inv.issued_at.date() if inv.issued_at else inv.created_at.date(),
                "description": f"Invoice Issued: {inv.reference_number}",
                "debit": float(inv.amount), # Client owes us
                "credit": 0,
                "type": "invoice"
            })
            
        for p in payments:
            ledger.append({
                "date": p.received_at.date(),
                "description": f"Payment Received ({p.get_method_display()})",
                "debit": 0,
                "credit": float(p.amount), # Client paid
                "type": "payment"
            })
            
        ledger.sort(key=lambda x: x["date"])
        
        # Calculate running balance
        balance = 0
        for entry in ledger:
            balance += entry["debit"] - entry["credit"]
            entry["balance"] = balance
            
        return {"client": client.display_name, "code": client.client_code, "ledger": ledger}

    @staticmethod
    def get_income_statement():
        """Generates a detailed Profit & Loss statement."""
        # Revenue (Confirmed Payments)
        revenue = Payment.objects.filter(confirmed_at__isnull=False).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        
        # Cost of Sales (Direct Costs - e.g., Airtime production / DJ Fees)
        # For now, let's group some expense categories as COS
        cos = Expense.objects.filter(category__in=["marketing", "licensing"]).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        
        gross_profit = revenue - cos
        
        # Operating Expenses
        opex = Expense.objects.exclude(category__in=["marketing", "licensing"]).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        
        net_profit = gross_profit - opex
        
        return {
            "revenue": float(revenue),
            "cost_of_sales": float(cos),
            "gross_profit": float(gross_profit),
            "operating_expenses": float(opex),
            "net_profit": float(net_profit),
        }

    @staticmethod
    def get_payment_method_breakdown():
        """Aggregates revenue by payment method."""
        payments = Payment.objects.filter(confirmed_at__isnull=False).values('method').annotate(total=Sum('amount'))
        
        result = []
        for p in payments:
            label = p['method'].replace("_", " ").title()
            result.append({"name": label, "value": float(p['total'])})
        return result

    @staticmethod
    def get_product_category_breakdown():
        """Aggregates revenue by product/invoice category."""
        payments = Payment.objects.filter(confirmed_at__isnull=False).values('invoice__category').annotate(total=Sum('amount'))
        
        result = []
        for p in payments:
            label = p['invoice__category'].replace("_", " ").title()
            result.append({"name": label, "value": float(p['total'])})
        return result