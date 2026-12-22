from django.db.models import Sum, Q
from django.utils import timezone
from decimal import Decimal
from finance.constants import InvoiceStatus
from finance.models import Payment, Expense, Invoice, Refund, RefundStatus
from clients.models import Client

class FinancialReportingService:
    
    @staticmethod
    def get_cashbook_data():
        """Generates a 3-Column Cashbook (Cash, Bank/MoMo, Discount)."""
        payments = Payment.objects.filter(confirmed_at__isnull=False).select_related("invoice__client")
        expenses = Expense.objects.all()
        refunds = Refund.objects.filter(status=RefundStatus.PROCESSED).select_related("payment__invoice__client")
        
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
            # Expenses recorded before the payment method was asked for have
            # none; those keep the old rule (utilities in cash, the rest bank).
            in_cash = e.payment_method == "cash" if e.payment_method else e.category == "utilities"
            cash_amount = float(e.amount) if in_cash else 0
            bank_amount = 0 if in_cash else float(e.amount)
            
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
            
        for r in refunds:
            # Paid back the way the client paid.
            in_cash = r.payment.method == "cash"
            transactions.append({
                "date": timezone.localtime(r.updated_at).date(),
                "description": f"Refund: {r.payment.invoice.client.display_name} ({r.payment.invoice.reference_number})",
                "reference": r.payment.receipt_number,
                "cash_in": 0,
                "bank_in": 0,
                "cash_out": float(r.amount) if in_cash else 0,
                "bank_out": 0 if in_cash else float(r.amount),
                "type": "refund"
            })

        # Sort by date
        transactions.sort(key=lambda x: x["date"])
        return transactions

    @staticmethod
    def get_client_ledger(client_id):
        """Generates a statement of account for a specific client."""
        client = Client.objects.get(id=client_id)
        # Drafts were never sent and cancelled invoices are no longer owed.
        invoices = (
            Invoice.objects.filter(client=client)
            .exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])
            .order_by("issued_at")
        )
        payments = Payment.objects.filter(invoice__client=client, confirmed_at__isnull=False).order_by("received_at")
        refunds = Refund.objects.filter(
            payment__invoice__client=client, status=RefundStatus.PROCESSED,
        ).select_related("payment").order_by("updated_at")
        
        ledger = []
        
        for inv in invoices:
            ledger.append({
                "date": inv.issued_at.date() if inv.issued_at else inv.created_at.date(),
                "description": f"Invoice Issued: {inv.reference_number}",
                "reference": inv.reference_number,
                "debit": float(inv.amount), # Client owes us
                "credit": 0,
                "type": "invoice"
            })
            
        for p in payments:
            ledger.append({
                "date": p.received_at.date(),
                "description": f"Payment Received ({p.get_method_display()})",
                "reference": p.receipt_number or p.reference_number,
                "debit": 0,
                "credit": float(p.amount), # Client paid
                "type": "payment"
            })
            
        for r in refunds:
            ledger.append({
                "date": timezone.localtime(r.updated_at).date(),
                "description": "Refund Paid to Client",
                "reference": r.payment.receipt_number,
                "debit": float(r.amount),
                "credit": 0,
                "type": "refund"
            })

        ledger.sort(key=lambda x: x["date"])
        
        # Calculate running balance
        balance = 0
        for entry in ledger:
            balance += entry["debit"] - entry["credit"]
            entry["balance"] = balance
            
        return {"client": client.display_name, "code": client.client_code, "ledger": ledger}

    # Expense categories counted as the direct cost of making sales.
    COST_OF_SALES = ("marketing", "licensing")

    @classmethod
    def get_income_statement(cls, start=None, end=None):
        """Profit & Loss between two dates (inclusive); all time without them."""
        payments = Payment.objects.filter(confirmed_at__isnull=False)
        refunds = Refund.objects.filter(status=RefundStatus.PROCESSED)
        expenses = Expense.objects.all()
        if start:
            payments = payments.filter(received_at__date__gte=start)
            # Paying a refund out is the last change made to it.
            refunds = refunds.filter(updated_at__date__gte=start)
            expenses = expenses.filter(incurred_on__gte=start)
        if end:
            payments = payments.filter(received_at__date__lte=end)
            refunds = refunds.filter(updated_at__date__lte=end)
            expenses = expenses.filter(incurred_on__lte=end)

        zero = Decimal("0.00")
        gross = payments.aggregate(total=Sum("amount"))["total"] or zero
        refunded = refunds.aggregate(total=Sum("amount"))["total"] or zero
        revenue = gross - refunded

        labels = dict(Expense._meta.get_field("category").choices)
        lines = [
            {
                "category": row["category"],
                "label": labels.get(row["category"], row["category"]),
                "total": row["total"],
                "is_cost_of_sales": row["category"] in cls.COST_OF_SALES,
            }
            for row in expenses.order_by().values("category").annotate(total=Sum("amount")).order_by("-total")
        ]
        cos = sum((line["total"] for line in lines if line["is_cost_of_sales"]), zero)
        opex = sum((line["total"] for line in lines if not line["is_cost_of_sales"]), zero)

        return {
            "start": start,
            "end": end,
            "gross_revenue": float(gross),
            "refunds": float(refunded),
            "revenue": float(revenue),
            "cost_of_sales": float(cos),
            "gross_profit": float(revenue - cos),
            "operating_expenses": float(opex),
            "net_profit": float(revenue - cos - opex),
            "expense_lines": [{**line, "total": float(line["total"])} for line in lines],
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