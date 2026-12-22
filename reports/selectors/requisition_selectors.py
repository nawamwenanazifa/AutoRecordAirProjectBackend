"""
reports/selectors/requisition_selectors.py
==========================================

Requisition reports (§10 of the Requisition spec). Read-only.

A period covers whole days, both ends included. Drafts are left out
everywhere: they were never sent to anybody. A requisition closed
without payment was declined (see RequisitionQuerySet).
"""
from datetime import date

from django.db.models import Avg, Count, F, Q, Sum
from django.db.models.functions import TruncMonth

from finance.constants import BudgetStatus
from finance.models import Budget
from finance.services.requisition_ledger import budget_usage, committed_total
from requisitions.models import Requisition

TREND_MONTHS = 12


def _submitted(start, end):
    return Requisition.objects.filter(submitted_at__date__gte=start, submitted_at__date__lte=end).order_by()


def _authorized(start, end):
    return Requisition.objects.authorized().filter(
        director_decided_at__date__gte=start, director_decided_at__date__lte=end,
    )


def requisitions_by_department(*, start, end):
    """Requisitions submitted in the period, per department."""
    paid, declined = Q(payment_processed_at__isnull=False), Q(pk__in=Requisition.objects.declined().values("pk"))
    rows = (
        _submitted(start, end)
        .values("department_id", "department__name")
        .annotate(
            count=Count("id"), total_amount=Sum("amount_requested"),
            paid_amount=Sum("amount_requested", filter=paid), declined=Count("id", filter=declined),
        )
        .order_by("-total_amount")
    )
    return [
        {
            "department_id": str(row["department_id"]) if row["department_id"] else None,
            "department_name": row["department__name"] or "No department set",
            "count": row["count"],
            "declined": row["declined"],
            "total_amount": float(row["total_amount"] or 0),
            "paid_amount": float(row["paid_amount"] or 0),
        }
        for row in rows
    ]


def approved_vs_declined_rate(*, start, end):
    """What became of the requisitions submitted in the period. The rates
    are shares of the ones already decided."""
    base = _submitted(start, end)
    total = base.count()
    authorized, declined, paid = base.authorized().count(), base.declined().count(), base.paid().count()
    decided = authorized + declined
    return {
        "total": total,
        "authorized": authorized,
        "paid": paid,
        "declined": declined,
        "in_progress": total - decided,
        "approval_rate_pct": round(100 * authorized / decided, 1) if decided else None,
        "decline_rate_pct": round(100 * declined / decided, 1) if decided else None,
    }


def average_approval_time(*, start, end):
    """Average time from submission to the Director's authorization, for
    requisitions authorized in the period."""
    qs = _authorized(start, end).filter(submitted_at__isnull=False).order_by()
    found = qs.aggregate(count=Count("id"), average=Avg(F("director_decided_at") - F("submitted_at")))
    seconds = found["average"].total_seconds() if found["average"] is not None else None
    return {
        "count": found["count"],
        "avg_hours": round(seconds / 3600, 1) if seconds is not None else None,
        "avg_days": round(seconds / 86400, 1) if seconds is not None else None,
    }


def pending_approvals():
    """Requisitions waiting at each desk right now, with their value and
    when the oldest was submitted."""
    live = Requisition.objects.all().order_by()
    out = {}
    for desk, qs in (
        ("awaiting_finance", live.awaiting_finance()),
        ("awaiting_station_manager", live.awaiting_station_manager()),
        ("awaiting_director", live.awaiting_director()),
        ("awaiting_accountant", live.awaiting_accountant()),
        ("awaiting_closure", live.awaiting_closure()),
    ):
        found = qs.aggregate(count=Count("id"), total=Sum("amount_requested"))
        oldest = qs.order_by("submitted_at").values_list("submitted_at", flat=True).first()
        out[desk] = {
            "count": found["count"], "total_amount": float(found["total"] or 0), "oldest_submitted_at": oldest,
        }
    return out


def _months_back(day, count):
    index = day.year * 12 + day.month - 1 - count
    return date(index // 12, index % 12 + 1, 1)


def monthly_expenditure(*, end):
    """Paid requisitions per month, for the twelve months up to ``end``."""
    first = _months_back(end, TREND_MONTHS - 1)
    rows = (
        Requisition.objects.paid().order_by()
        .filter(payment_processed_at__date__gte=first, payment_processed_at__date__lte=end)
        .annotate(month=TruncMonth("payment_processed_at")).values("month")
        .annotate(total=Sum("amount_requested"), count=Count("id"))
    )
    found = {(r["month"].year, r["month"].month): r for r in rows}
    out = []
    for back in range(TREND_MONTHS - 1, -1, -1):
        month = _months_back(end, back)
        row = found.get((month.year, month.month))
        out.append({"month": month, "total": float(row["total"]) if row else 0.0, "count": row["count"] if row else 0})
    return out


def _name(user):
    return (user.get_full_name() or user.username) if user else ""


def director_authorized_payments(*, start, end):
    """Every requisition the Director authorized in the period."""
    qs = _authorized(start, end).select_related(
        "requester", "director", "department", "payment_executed_by",
    ).order_by("-director_decided_at")
    return [
        {
            "id": str(r.pk),
            "requisition_number": r.requisition_number,
            "amount_requested": float(r.amount_requested),
            "currency": r.currency,
            "requester_name": _name(r.requester),
            "department_name": r.department.name if r.department else "",
            "payee": r.payee or _name(r.requester),
            "director_name": _name(r.director),
            "director_decided_at": r.director_decided_at,
            "paid_at": r.payment_processed_at,
            "paid_by_name": _name(r.payment_executed_by),
            "payment_reference": r.payment_reference,
            "status": r.status,
            "status_display": r.get_status_display(),
        }
        for r in qs
    ]


def budget_utilization(*, start, end):
    """Approved and closed budgets that run in the period: allocated,
    spent (actual), committed and remaining over each budget's own dates."""
    budgets = (
        Budget.objects.filter(
            status__in=[BudgetStatus.APPROVED, BudgetStatus.CLOSED], period_start__lte=end, period_end__gte=start,
        ).select_related("department").order_by("period_start", "name")
    )
    rows = []
    for budget in budgets:
        usage = budget_usage(budget)
        used = usage["spent"] + usage["committed"]
        rows.append({
            "budget_id": str(budget.pk),
            "name": budget.name,
            "department_name": budget.department.name if budget.department else "Whole station",
            "period_start": budget.period_start, "period_end": budget.period_end,
            "amount": float(budget.amount),
            "spent": float(usage["spent"]), "committed": float(usage["committed"]),
            "remaining": float(usage["remaining"]),
            "used_pct": round(float(100 * used / budget.amount), 1) if budget.amount else None,
        })
    return rows


def requisition_reports(*, start, end):
    """All section 10 reports at once."""
    return {
        "start": start,
        "end": end,
        "by_department": requisitions_by_department(start=start, end=end),
        "approval_rate": approved_vs_declined_rate(start=start, end=end),
        "approval_time": average_approval_time(start=start, end=end),
        "pending": pending_approvals(),
        "monthly_expenditure": monthly_expenditure(end=end),
        "director_authorized": director_authorized_payments(start=start, end=end),
        "budget_utilization": budget_utilization(start=start, end=end),
        "committed_now": float(committed_total()),
    }


__all__ = [
    "approved_vs_declined_rate",
    "average_approval_time",
    "budget_utilization",
    "director_authorized_payments",
    "monthly_expenditure",
    "pending_approvals",
    "requisition_reports",
    "requisitions_by_department",
]
