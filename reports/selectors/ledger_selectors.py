"""
reports/selectors/ledger_selectors.py
=====================================

Receivables and payables: who owes the station money, and whom the
station owes, each aged into the standard buckets.

Receivables (aged debtors)
--------------------------
Every invoice that has been issued and is not cancelled, less the
payments Finance has confirmed up to the report date. An invoice is
due on ``due_at``; an invoice raised without one is due on the day it
was issued. Age is counted in days past that due date.

Payables (what the station owes)
--------------------------------
Two kinds of money are owed out of the station:

* requisitions the Director has authorised that the Accountant has not
  yet paid, owed to the payee named on the requisition (or, when none is
  named, to the staff member who raised it); and
* client refunds the Director has authorised that have not been paid out.

Both are aged from the day they were authorised. Requisitions and
refunds still moving through approval are not owed yet; they are
reported separately as "awaiting approval" so Finance can see what is
coming, and are not part of the totals.
"""
from datetime import date
from decimal import Decimal

from django.db.models import DecimalField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from finance.constants import InvoiceStatus
from finance.models import Invoice
from finance.models.refund_model import Refund, RefundStatus
from requisitions.constants import RequisitionStatus
from requisitions.models import Requisition

ZERO = Decimal("0.00")

# (key, label, lowest day, highest day or None). "current" is anything
# not yet past its due date.
RECEIVABLE_BUCKETS = (
    ("current", "Not yet due", None, 0),
    ("days_1_30", "1–30 days", 1, 30),
    ("days_31_60", "31–60 days", 31, 60),
    ("days_61_90", "61–90 days", 61, 90),
    ("days_over_90", "Over 90 days", 91, None),
)

PAYABLE_BUCKETS = (
    ("days_0_30", "0–30 days", None, 30),
    ("days_31_60", "31–60 days", 31, 60),
    ("days_61_90", "61–90 days", 61, 90),
    ("days_over_90", "Over 90 days", 91, None),
)

# Requisitions between "submitted" and "authorised" are commitments in
# the pipeline, not debts.
REQUISITION_PIPELINE = (
    RequisitionStatus.SUBMITTED,
    RequisitionStatus.UNDER_FINANCE_REVIEW,
    RequisitionStatus.SENT_TO_STATION_MANAGER,
    RequisitionStatus.APPROVED_BY_STATION_MANAGER,
    RequisitionStatus.SENT_TO_DIRECTOR,
)
REFUND_PIPELINE = (RefundStatus.PENDING, RefundStatus.APPROVED)


def _bucket_for(days, buckets):
    for key, _label, low, high in buckets:
        if (low is None or days >= low) and (high is None or days <= high):
            return key
    return buckets[-1][0]


def _empty_buckets(buckets):
    return {key: ZERO for key, *_ in buckets}


def _bucket_meta(buckets):
    return [{"key": key, "label": label} for key, label, *_ in buckets]


def _local_date(value):
    if value is None:
        return None
    if isinstance(value, date) and not hasattr(value, "hour"):
        return value
    return timezone.localtime(value).date()


def _money(value):
    return f"{(value or ZERO):.2f}"


def _client_name(client):
    return client.display_name if client else "Unknown client"


def _group(rows, *, key, name, buckets, extra=None):
    """Roll detail rows up into one row per key, largest balance first."""
    groups = {}
    for row in rows:
        g = groups.get(row[key])
        if g is None:
            g = groups[row[key]] = {
                key: row[key],
                "name": row[name],
                "count": 0,
                "total": ZERO,
                "oldest_days": 0,
                "buckets": _empty_buckets(buckets),
                **({field: row.get(field, "") for field in (extra or [])}),
            }
        g["count"] += 1
        g["total"] += row["_balance"]
        g["buckets"][row["bucket"]] += row["_balance"]
        g["oldest_days"] = max(g["oldest_days"], row["days"])
    out = sorted(groups.values(), key=lambda g: g["total"], reverse=True)
    for g in out:
        g["total"] = _money(g["total"])
        g["buckets"] = {k: _money(v) for k, v in g["buckets"].items()}
    return out


def _finish(rows):
    for row in rows:
        row.pop("_balance", None)
    return rows


# =============================================================================
# RECEIVABLES
# =============================================================================

def receivables_report(*, as_of=None, client_id=None):
    """Aged debtors as at ``as_of`` (default: today).

    Returns ``{as_of, currency, buckets, summary, by_client, invoices}``.
    Money is returned as strings with two decimals so nothing is lost
    to float rounding on the way to the browser.
    """
    as_of = as_of or timezone.localdate()

    paid_filter = Q(
        payments__confirmed_at__isnull=False,
        payments__is_deleted=False,
        payments__received_at__date__lte=as_of,
    )
    qs = (
        Invoice.objects
        .exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED])
        .filter(Q(issued_at__isnull=True, created_at__date__lte=as_of) | Q(issued_at__date__lte=as_of))
        .select_related("client")
        .annotate(
            paid=Coalesce(
                Sum("payments__amount", filter=paid_filter),
                Value(ZERO),
                output_field=DecimalField(max_digits=14, decimal_places=2),
            ),
        )
        .order_by("due_at", "issued_at")
    )
    if client_id:
        qs = qs.filter(client_id=client_id)

    rows = []
    for inv in qs:
        balance = inv.amount - inv.paid
        if balance <= 0:
            continue
        due = inv.due_at or _local_date(inv.issued_at) or _local_date(inv.created_at)
        days = (as_of - due).days
        rows.append({
            "invoice_id": str(inv.pk),
            "reference_number": inv.reference_number,
            "client_id": str(inv.client_id),
            "client_name": _client_name(inv.client),
            "client_phone": inv.client.phone_number if inv.client else "",
            "status": inv.status,
            "issued_on": _local_date(inv.issued_at),
            "due_on": due,
            "days": max(days, 0),
            "bucket": _bucket_for(days, RECEIVABLE_BUCKETS),
            "amount": _money(inv.amount),
            "paid": _money(inv.paid),
            "balance": _money(balance),
            "_balance": balance,
        })

    totals = _empty_buckets(RECEIVABLE_BUCKETS)
    for row in rows:
        totals[row["bucket"]] += row["_balance"]
    total = sum(totals.values(), ZERO)
    overdue = total - totals["current"]

    by_client = _group(
        rows, key="client_id", name="client_name",
        buckets=RECEIVABLE_BUCKETS, extra=["client_phone"],
    )
    return {
        "as_of": as_of,
        "currency": "UGX",
        "buckets": _bucket_meta(RECEIVABLE_BUCKETS),
        "summary": {
            "total": _money(total),
            "overdue": _money(overdue),
            "invoice_count": len(rows),
            "client_count": len(by_client),
            "buckets": {k: _money(v) for k, v in totals.items()},
        },
        "by_client": by_client,
        "invoices": _finish(rows),
    }


# =============================================================================
# PAYABLES
# =============================================================================

def _requisition_payee(req):
    named = (getattr(req, "payee", "") or "").strip()
    if named:
        return named
    requester = req.requester
    return (requester.get_full_name() or requester.username) if requester else "Unknown"


def payables_report(*, as_of=None):
    """What the station owes as at ``as_of`` (default: today).

    Returns ``{as_of, currency, buckets, summary, by_payee, items,
    awaiting_approval}``.
    """
    as_of = as_of or timezone.localdate()
    rows = []

    reqs = (
        Requisition.objects
        .filter(status=RequisitionStatus.AUTHORIZED)
        .select_related("requester", "department")
        .order_by("director_decided_at")
    )
    for req in reqs:
        since = _local_date(req.director_decided_at) or _local_date(req.updated_at)
        days = max((as_of - since).days, 0)
        payee = _requisition_payee(req)
        rows.append({
            "source": "requisition",
            "source_label": "Requisition",
            "id": str(req.pk),
            "reference_number": req.requisition_number,
            "payee_key": f"payee:{payee.lower()}",
            "payee": payee,
            "description": req.description,
            "category": req.get_category_display(),
            "department": req.department.name if req.department else "",
            "authorized_on": since,
            "days": days,
            "bucket": _bucket_for(days, PAYABLE_BUCKETS),
            "balance": _money(req.amount_requested),
            "_balance": req.amount_requested,
        })

    refunds = (
        Refund.objects
        .filter(status=RefundStatus.AUTHORIZED)
        .select_related("payment__invoice__client")
        .order_by("updated_at")
    )
    for refund in refunds:
        # Refunds keep no authorisation timestamp; once authorised the
        # only further change is paying it out, so updated_at is when
        # the Director authorised it.
        since = _local_date(refund.updated_at)
        days = max((as_of - since).days, 0)
        invoice = refund.payment.invoice
        payee = _client_name(invoice.client)
        rows.append({
            "source": "refund",
            "source_label": "Client refund",
            "id": str(refund.pk),
            "reference_number": invoice.reference_number,
            "payee_key": f"client:{invoice.client_id}",
            "payee": payee,
            "description": refund.reason,
            "category": "Refund",
            "department": "",
            "authorized_on": since,
            "days": days,
            "bucket": _bucket_for(days, PAYABLE_BUCKETS),
            "balance": _money(refund.amount),
            "_balance": refund.amount,
        })

    rows.sort(key=lambda r: r["days"], reverse=True)

    totals = _empty_buckets(PAYABLE_BUCKETS)
    by_source = {"requisition": ZERO, "refund": ZERO}
    for row in rows:
        totals[row["bucket"]] += row["_balance"]
        by_source[row["source"]] += row["_balance"]
    total = sum(totals.values(), ZERO)

    by_payee = _group(rows, key="payee_key", name="payee", buckets=PAYABLE_BUCKETS)

    pipeline_reqs = Requisition.objects.filter(status__in=REQUISITION_PIPELINE).aggregate(
        total=Sum("amount_requested"),
    )["total"] or ZERO
    pipeline_req_count = Requisition.objects.filter(status__in=REQUISITION_PIPELINE).count()
    pipeline_refunds_qs = Refund.objects.filter(status__in=REFUND_PIPELINE)
    pipeline_refunds = pipeline_refunds_qs.aggregate(total=Sum("amount"))["total"] or ZERO

    return {
        "as_of": as_of,
        "currency": "UGX",
        "buckets": _bucket_meta(PAYABLE_BUCKETS),
        "summary": {
            "total": _money(total),
            "item_count": len(rows),
            "payee_count": len(by_payee),
            "requisitions": _money(by_source["requisition"]),
            "refunds": _money(by_source["refund"]),
            "over_30_days": _money(total - totals["days_0_30"]),
            "buckets": {k: _money(v) for k, v in totals.items()},
        },
        "awaiting_approval": {
            "requisitions": _money(pipeline_reqs),
            "requisition_count": pipeline_req_count,
            "refunds": _money(pipeline_refunds),
            "refund_count": pipeline_refunds_qs.count(),
        },
        "by_payee": by_payee,
        "items": _finish(rows),
    }


__all__ = ["payables_report", "receivables_report"]
