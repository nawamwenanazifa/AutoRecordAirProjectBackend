"""
reports/selectors/requisition_selectors.py
==========================================

Requisition reports (§10 of the Requisition spec). Read-only
aggregations over the requisitions table.
"""
from django.db.models import Avg, Count, DurationField, F, Sum
from django.db.models.functions import Extract

from requisitions.constants import RequisitionStatus
from requisitions.models import Requisition, RequisitionStatusChange


def requisitions_by_department(*, start, end):
    """Count of requisitions grouped by department over a period."""
    rows = (
        Requisition.objects
        .filter(created_at__date__gte=start, created_at__date__lte=end)
        .values("department_id", "department__name")
        .annotate(count=Count("id"), total_amount=Sum("amount_requested"))
        .order_by("-count")
    )
    return [
        {
            "department_id": str(row["department_id"]) if row["department_id"] else None,
            "department_name": row["department__name"] or "Unassigned",
            "count": row["count"],
            "total_amount": float(row["total_amount"] or 0),
        }
        for row in rows
    ]


def approved_vs_declined_rate(*, start, end):
    """Ratio of approved to declined requisitions over a period."""
    base = Requisition.objects.filter(
        created_at__date__gte=start, created_at__date__lte=end,
    )
    total = base.count()
    if total == 0:
        return {
            "total": 0, "authorized": 0, "paid_or_closed": 0,
            "declined": 0, "still_open": 0,
            "approval_rate_pct": 0.0, "decline_rate_pct": 0.0,
        }

    authorized = base.filter(
        status__in=[
            RequisitionStatus.AUTHORIZED,
            RequisitionStatus.PAYMENT_PROCESSED,
            RequisitionStatus.CLOSED,
        ]
    ).count()
    declined = base.filter(
        status__in=[
            RequisitionStatus.DECLINED_BY_STATION_MANAGER,
            RequisitionStatus.DECLINED_BY_DIRECTOR,
        ]
    ).count()
    paid_or_closed = base.filter(
        status__in=[
            RequisitionStatus.PAYMENT_PROCESSED,
            RequisitionStatus.CLOSED,
        ]
    ).count()
    still_open = base.open_requisitions().count()

    decided = authorized + declined
    return {
        "total": total,
        "authorized": authorized,
        "paid_or_closed": paid_or_closed,
        "declined": declined,
        "still_open": still_open,
        "approval_rate_pct": round(100 * authorized / decided, 2) if decided else 0,
        "decline_rate_pct": round(100 * declined / decided, 2) if decided else 0,
    }


def average_approval_time(*, start, end):
    """Average time from submission to Director authorization.

    Uses the Requisition columns rather than the history table —
    submitted_at and director_decided_at are both set by the workflow
    service and are guaranteed present for any requisition that
    reached AUTHORIZED.
    """
    qs = Requisition.objects.filter(
        created_at__date__gte=start, created_at__date__lte=end,
        submitted_at__isnull=False,
        director_decided_at__isnull=False,
        status__in=[
            RequisitionStatus.AUTHORIZED,
            RequisitionStatus.PAYMENT_PROCESSED,
            RequisitionStatus.CLOSED,
        ],
    )
    rows = qs.annotate(
        delta=F("director_decided_at") - F("submitted_at"),
    )
    durations = [row.delta for row in rows if row.delta is not None]
    if not durations:
        return {"count": 0, "avg_hours": None, "avg_days": None}

    total_seconds = sum(d.total_seconds() for d in durations)
    avg_seconds = total_seconds / len(durations)
    return {
        "count": len(durations),
        "avg_hours": round(avg_seconds / 3600, 2),
        "avg_days": round(avg_seconds / 86400, 2),
    }


def pending_approvals():
    """Requisitions currently waiting at each stage.

    The dashboard calls this to show the live approval queue depth.
    """
    return {
        "awaiting_finance": Requisition.objects.awaiting_finance().count(),
        "awaiting_station_manager": Requisition.objects.awaiting_station_manager().count(),
        "awaiting_director": Requisition.objects.awaiting_director().count(),
        "awaiting_accountant": Requisition.objects.awaiting_accountant().count(),
        "awaiting_closure": Requisition.objects.awaiting_closure().count(),
    }


def monthly_expenditure(*, start, end):
    """Total amount authorized by month over a period."""
    from django.db.models.functions import TruncMonth

    rows = (
        Requisition.objects
        .filter(
            director_decided_at__date__gte=start,
            director_decided_at__date__lte=end,
            status__in=[
                RequisitionStatus.AUTHORIZED,
                RequisitionStatus.PAYMENT_PROCESSED,
                RequisitionStatus.CLOSED,
            ],
        )
        .annotate(month=TruncMonth("director_decided_at"))
        .values("month")
        .annotate(total=Sum("amount_requested"))
        .order_by("month")
    )
    return [
        {"month": row["month"], "total": float(row["total"] or 0)}
        for row in rows
    ]


def director_authorized_payments(*, start, end):
    """List of requisitions the Director authorized over a period."""
    qs = Requisition.objects.filter(
        director_decided_at__date__gte=start,
        director_decided_at__date__lte=end,
        status__in=[
            RequisitionStatus.AUTHORIZED,
            RequisitionStatus.PAYMENT_PROCESSED,
            RequisitionStatus.CLOSED,
        ],
    ).select_related("requester", "director", "department").order_by("-director_decided_at")

    return [
        {
            "requisition_number": r.requisition_number,
            "amount_requested": float(r.amount_requested),
            "currency": r.currency,
            "requester_name": (
                f"{r.requester.first_name} {r.requester.last_name}".strip()
                or r.requester.username
            ),
            "department_name": r.department.name if r.department else None,
            "director_decided_at": r.director_decided_at,
            "status": r.status,
        }
        for r in qs
    ]


__all__ = [
    "approved_vs_declined_rate",
    "average_approval_time",
    "director_authorized_payments",
    "monthly_expenditure",
    "pending_approvals",
    "requisitions_by_department",
]