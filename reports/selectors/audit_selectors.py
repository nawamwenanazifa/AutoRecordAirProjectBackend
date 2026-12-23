"""
reports/selectors/audit_selectors.py
====================================

The "Audit-Ready Reports" of spec section 2.C, for one period:

    daily cash report, revenue by program, revenue by department,
    client outstanding balances, payment method breakdown,
    profit & loss statement and cash flow summary

plus the monthly / quarterly financial report for a year.

Every figure follows the same rules, so the reports agree with each
other and with the income statement:

* money in  = payments Finance has confirmed, on the day received;
* refunds   = refunds paid out, on the day they were paid out;
* money out = recorded expenses, on the day incurred.

Money is returned as strings with two decimals, as in the receivables
report, so nothing is lost to float rounding.
"""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, Sum
from django.db.models.functions import Coalesce, TruncDate, TruncMonth

from accounts.models import Department
from core.constants.choices import PaymentMethod
from finance.constants import InvoiceStatus
from finance.models import Expense, Invoice, Payment, Refund, RefundStatus
from finance.services.reporting_service import FinancialReportingService
from reports.selectors.ledger_selectors import receivables_report

ZERO = Decimal("0.00")


def _money(value):
    return f"{(value or ZERO):.2f}"


def _total(qs):
    return qs.aggregate(total=Sum("amount"))["total"] or ZERO


def _payments():
    return Payment.objects.filter(confirmed_at__isnull=False).order_by()


def _refunds():
    # Paying a refund out is the last change made to it, so updated_at
    # is the day the money left.
    return Refund.objects.filter(status=RefundStatus.PROCESSED).order_by()


def _in_period(start, end):
    return (
        _payments().filter(received_at__date__gte=start, received_at__date__lte=end),
        _refunds().filter(updated_at__date__gte=start, updated_at__date__lte=end),
        Expense.objects.filter(incurred_on__gte=start, incurred_on__lte=end).order_by(),
    )


def _sums(qs, key):
    return {row["key"]: row["total"] for row in qs.annotate(key=key).values("key").annotate(total=Sum("amount"))}


def _daily_cash(payments, refunds, expenses, opening):
    received = defaultdict(dict)
    for row in payments.annotate(day=TruncDate("received_at")).values("day", "method").annotate(total=Sum("amount")):
        received[row["day"]][row["method"]] = row["total"]
    refunded = _sums(refunds, TruncDate("updated_at"))
    spent = {r["incurred_on"]: r["total"] for r in expenses.values("incurred_on").annotate(total=Sum("amount"))}

    rows, balance = [], opening
    for day in sorted({*received, *refunded, *spent}):
        methods = received.get(day, {})
        money_in = sum(methods.values(), ZERO)
        money_out = refunded.get(day, ZERO) + spent.get(day, ZERO)
        balance += money_in - money_out
        rows.append({
            "date": day,
            **{m: _money(methods.get(m)) for m in PaymentMethod.values},
            "total_in": _money(money_in),
            "refunds": _money(refunded.get(day)),
            "expenses": _money(spent.get(day)),
            "net": _money(money_in - money_out),
            "balance": _money(balance),
        })
    return rows


def _by_program(payments, refunds):
    groups = {}
    for row in payments.values("invoice__program_id", "invoice__program__name").annotate(
        total=Sum("amount"), count=Count("id"),
    ):
        groups[row["invoice__program_id"]] = {
            "name": row["invoice__program__name"], "received": row["total"], "payments": row["count"], "refunds": ZERO,
        }
    for row in refunds.values("payment__invoice__program_id", "payment__invoice__program__name").annotate(
        total=Sum("amount"),
    ):
        group = groups.setdefault(row["payment__invoice__program_id"], {
            "name": row["payment__invoice__program__name"], "received": ZERO, "payments": 0, "refunds": ZERO,
        })
        group["refunds"] = row["total"]
    rows = sorted(groups.items(), key=lambda item: item[1]["received"] - item[1]["refunds"], reverse=True)
    return [
        {
            "program_id": str(pk) if pk else None,
            "name": g["name"] or "No program on the invoice",
            "payments": g["payments"],
            "received": _money(g["received"]),
            "refunds": _money(g["refunds"]),
            "revenue": _money(g["received"] - g["refunds"]),
        }
        for pk, g in rows
    ]


def _by_department(payments, refunds, expenses):
    """Revenue goes to the invoice's department, else its program's."""
    received = _sums(payments, Coalesce("invoice__department_id", "invoice__program__department_id"))
    refunded = _sums(refunds, Coalesce("payment__invoice__department_id", "payment__invoice__program__department_id"))
    spent = {r["department_id"]: r["total"] for r in expenses.values("department_id").annotate(total=Sum("amount"))}
    names = dict(Department.all_objects.values_list("pk", "name"))

    rows = []
    for pk in {*received, *refunded, *spent}:
        revenue = received.get(pk, ZERO) - refunded.get(pk, ZERO)
        rows.append((revenue, {
            "department_id": str(pk) if pk else None,
            "name": names.get(pk, "No department set"),
            "revenue": _money(revenue),
            "expenses": _money(spent.get(pk)),
            "net": _money(revenue - spent.get(pk, ZERO)),
        }))
    return [row for _, row in sorted(rows, key=lambda r: (-r[0], r[1]["name"]))]


def department_money(*, start, end):
    """Revenue, expenses and net of each department between two dates."""
    return _by_department(*_in_period(start, end))


def _by_method(payments):
    labels = dict(PaymentMethod.choices)
    found = {
        r["method"]: r for r in payments.values("method").annotate(total=Sum("amount"), count=Count("id"))
    }
    return [
        {
            "method": m, "label": labels[m],
            "payments": found[m]["count"] if m in found else 0,
            "total": _money(found[m]["total"] if m in found else ZERO),
        }
        for m in PaymentMethod.values
    ]


def _by_category(payments):
    labels = dict(Invoice._meta.get_field("category").choices)
    rows = payments.values("invoice__category").annotate(total=Sum("amount"), count=Count("id")).order_by("-total")
    return [
        {
            "category": r["invoice__category"],
            "label": labels.get(r["invoice__category"], r["invoice__category"]),
            "payments": r["count"], "total": _money(r["total"]),
        }
        for r in rows
    ]


def audit_reports(*, start, end):
    """All section 2.C reports between two dates, both inclusive."""
    payments, refunds, expenses = _in_period(start, end)
    received, refunded, spent = _total(payments), _total(refunds), _total(expenses)
    opening = (
        _total(_payments().filter(received_at__date__lt=start))
        - _total(_refunds().filter(updated_at__date__lt=start))
        - _total(Expense.objects.filter(incurred_on__lt=start))
    )
    receivables = receivables_report(as_of=end)
    by_method = _by_method(payments)

    return {
        "start": start,
        "end": end,
        "currency": "UGX",
        "daily_cash": _daily_cash(payments, refunds, expenses, opening),
        "revenue_by_program": _by_program(payments, refunds),
        "revenue_by_department": _by_department(payments, refunds, expenses),
        "revenue_by_category": _by_category(payments),
        "payment_methods": by_method,
        "outstanding": {
            "as_of": end,
            "total": receivables["summary"]["total"],
            "overdue": receivables["summary"]["overdue"],
            "clients": [
                {k: c[k] for k in ("client_id", "name", "client_phone", "count", "total", "oldest_days")}
                for c in receivables["by_client"]
            ],
        },
        "profit_and_loss": FinancialReportingService.get_income_statement(start=start, end=end),
        "cash_flow": {
            "opening_balance": _money(opening),
            "inflows": [{"label": m["label"], "total": m["total"]} for m in by_method],
            "total_in": _money(received),
            "refunds": _money(refunded),
            "expenses": _money(spent),
            "total_out": _money(refunded + spent),
            "net": _money(received - refunded - spent),
            "closing_balance": _money(opening + received - refunded - spent),
        },
    }


def periodic_report(*, year, by="month"):
    """The year month by month, or quarter by quarter (``by="quarter"``)."""
    start, end = date(year, 1, 1), date(year, 12, 31)
    payments, refunds, expenses = _in_period(start, end)
    invoices = (
        Invoice.objects.exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])
        .filter(issued_at__date__gte=start, issued_at__date__lte=end).order_by()
    )

    months = {m: dict.fromkeys(("invoiced", "received", "refunds", "expenses"), ZERO) for m in range(1, 13)}
    for key, qs, field in (
        ("invoiced", invoices, "issued_at"), ("received", payments, "received_at"),
        ("refunds", refunds, "updated_at"), ("expenses", expenses, "incurred_on"),
    ):
        for month, total in _sums(qs, TruncMonth(field)).items():
            months[month.month][key] = total

    size = 3 if by == "quarter" else 1
    rows = []
    for first in range(1, 13, size):
        sums = {k: sum((months[m][k] for m in range(first, first + size)), ZERO) for k in months[1]}
        rows.append(_periodic_row(sums, start=date(year, first, 1), end=_month_end(year, first + size - 1)))
    totals = {k: sum((m[k] for m in months.values()), ZERO) for k in months[1]}
    return {
        "year": year, "by": by, "currency": "UGX", "rows": rows,
        "totals": _periodic_row(totals, start=start, end=end),
    }


def _periodic_row(sums, *, start, end):
    revenue = sums["received"] - sums["refunds"]
    return {
        "start": start, "end": end,
        "invoiced": _money(sums["invoiced"]),
        "revenue": _money(revenue),
        "expenses": _money(sums["expenses"]),
        "net": _money(revenue - sums["expenses"]),
    }


def _month_end(year, month):
    following = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return following - timedelta(days=1)


__all__ = ["audit_reports", "department_money", "periodic_report"]
