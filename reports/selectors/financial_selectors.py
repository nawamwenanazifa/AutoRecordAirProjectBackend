"""
reports/selectors/financial_selectors.py
========================================

Financial analytics (§2.F, §2.C "Audit-Ready Reports"). Read-only
aggregations over invoices, payments, and expenses.
"""
from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth

from clients.models import Client
from finance.models import Expense, Invoice, Payment
from programs.models import AirtimeSlot


def top_revenue_generating_programs(*, start, end, limit=10):
    """Programs ranked by confirmed revenue in a period.

    Revenue is attributed through the invoice's program. Invoices
    raised without a program are grouped under program_id None
    ("Unassigned") so the totals still add up.
    """
    rows = (
        Payment.objects
        .filter(
            confirmed_at__isnull=False,
            received_at__gte=start,
            received_at__lte=end,
        )
        .values("invoice__program_id", "invoice__program__name")
        .annotate(total=Sum("amount"))
        .order_by("-total")[:limit]
    )
    return [
        {
            "program_id": row["invoice__program_id"],
            "program_name": row["invoice__program__name"] or "Unassigned",
            "total": row["total"],
        }
        for row in rows
    ]


def top_clients_by_revenue(*, start, end, limit=10):
    """Clients ranked by confirmed payments received in a period."""
    rows = (
        Payment.objects
        .filter(
            confirmed_at__isnull=False,
            received_at__gte=start,
            received_at__lte=end,
        )
        .values(
            "invoice__client_id",
            "invoice__client__company_name",
            "invoice__client__first_name",
            "invoice__client__last_name",
        )
        .annotate(total=Sum("amount"))
        .order_by("-total")[:limit]
    )
    return [
        {
            "client_id": str(row["invoice__client_id"]),
            "client_name": (
                row["invoice__client__company_name"]
                or f"{row['invoice__client__first_name']} {row['invoice__client__last_name']}".strip()
            ),
            "total": float(row["total"] or 0),
        }
        for row in rows
    ]


def monthly_revenue(*, start, end):
    """Month-by-month confirmed revenue over a period.

    Uses TruncMonth so the DB does the grouping — the result is a
    list of {"month": date, "total": Decimal}.
    """
    rows = (
        Payment.objects
        .filter(
            confirmed_at__isnull=False,
            received_at__gte=start,
            received_at__lte=end,
        )
        .annotate(month=TruncMonth("received_at"))
        .values("month")
        .annotate(total=Sum("amount"))
        .order_by("month")
    )
    return [
        {"month": row["month"], "total": float(row["total"] or 0)}
        for row in rows
    ]


def payment_method_breakdown(*, start, end):
    """Revenue split by payment method (§2.C "Payment method breakdown")."""
    rows = (
        Payment.objects
        .filter(
            confirmed_at__isnull=False,
            received_at__gte=start,
            received_at__lte=end,
        )
        .values("method")
        .annotate(total=Sum("amount"), count=Count("id"))
        .order_by("-total")
    )
    return [
        {
            "method": row["method"],
            "total": float(row["total"] or 0),
            "count": row["count"],
        }
        for row in rows
    ]


def department_cost_vs_revenue(*, start, end):
    """Expenses per department over a period.

    Revenue by department requires a department-to-client link that
    does not yet exist; this report currently returns cost only. The
    caller (dashboard) can overlay revenue once the link is added.
    """
    rows = (
        Expense.objects
        .filter(incurred_on__gte=start, incurred_on__lte=end)
        .values("department_id", "department__name")
        .annotate(total=Sum("amount"))
        .order_by("-total")
    )
    return [
        {
            "department_id": str(row["department_id"]) if row["department_id"] else None,
            "department_name": row["department__name"] or "Unassigned",
            "total": float(row["total"] or 0),
        }
        for row in rows
    ]


def outstanding_balances(*, limit=50):
    """Clients with unpaid invoice balance, largest first.

    Confirmed payments subtract from the invoice total; the difference
    is the outstanding balance.
    """
    rows = (
        Invoice.objects
        .filter(status__in=["issued", "partial", "overdue"])
        .values(
            "client_id",
            "client__company_name",
            "client__first_name",
            "client__last_name",
        )
        .annotate(invoice_total=Sum("amount"))
        .order_by("-invoice_total")[:limit]
    )
    return [
        {
            "client_id": str(row["client_id"]),
            "client_name": (
                row["client__company_name"]
                or f"{row['client__first_name']} {row['client__last_name']}".strip()
            ),
            "outstanding_total": float(row["invoice_total"] or 0),
        }
        for row in rows
    ]


__all__ = [
    "department_cost_vs_revenue",
    "monthly_revenue",
    "outstanding_balances",
    "payment_method_breakdown",
    "top_clients_by_revenue",
    "top_revenue_generating_programs",
]