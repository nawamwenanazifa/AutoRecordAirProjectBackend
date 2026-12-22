"""finance/services/cash_handover_service.py

Daily collections for the front desk and the end-of-shift cash handover.

``day_collections`` answers "what came in on this day": every payment
recorded that day (by received time), split by method and by who took it.

``create_handover`` closes a cashier's shift: it reads the cashier's
clock-in for the day, totals the cash payments they recorded that day,
and stores what they physically handed over and the difference.
``receive_handover`` is the other half: someone else on the finance desk
counts the cash and acknowledges it.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Count, Sum
from django.utils import timezone

from core.constants.choices import PaymentMethod
from core.services.audit import record_audit_log
from core.services.identifiers import generate_reference_number
from finance.exceptions import CashHandoverNotFound, CashHandoverRefused
from finance.models import CashHandover, CashHandoverStatus, Payment

ZERO = Decimal("0")


def _day_bounds(day):
    start = timezone.make_aware(datetime.combine(day, datetime.min.time()))
    return start, start + timedelta(days=1)


def _payments_on(day, recorded_by=None):
    start, end = _day_bounds(day)
    qs = Payment.objects.filter(is_deleted=False, received_at__gte=start, received_at__lt=end)
    if recorded_by is not None:
        qs = qs.filter(recorded_by=recorded_by)
    return qs


def _name(user):
    if user is None:
        return ""
    return user.get_full_name() or user.username


def shift_for(user, day):
    """The user's clock-in, clock-out and minutes on the day, from attendance.

    An open shift on today counts up to now."""
    from hr.models import Attendance

    att = (
        Attendance.objects.filter(user=user, date=day, is_deleted=False)
        .order_by("-created_at").first()
    )
    if att is None or att.check_in is None:
        return {"clock_in": None, "clock_out": None, "shift_minutes": None, "clocked_in": False}
    minutes = att.worked_minutes
    open_now = att.check_out is None
    if open_now and day == timezone.localdate():
        minutes = att.worked_minutes_until(timezone.localtime().time())
    return {
        "clock_in": att.check_in,
        "clock_out": att.check_out,
        "shift_minutes": minutes,
        "clocked_in": open_now,
    }


def _totals(qs):
    agg = qs.aggregate(total=Sum("amount"), count=Count("id"))
    cash = qs.filter(method=PaymentMethod.CASH).aggregate(total=Sum("amount"))["total"] or ZERO
    return agg["total"] or ZERO, cash, agg["count"] or 0


def day_collections(*, day, user):
    """What came in on ``day``: station totals, by method, by cashier, and
    the user's own share, with every payment listed."""
    qs = _payments_on(day).select_related("invoice", "invoice__client", "recorded_by")
    total, cash, count = _totals(qs)
    confirmed = qs.filter(confirmed_at__isnull=False).aggregate(t=Sum("amount"))["t"] or ZERO
    labels = dict(PaymentMethod.choices)

    by_method = [
        {"method": row["method"], "label": labels.get(row["method"], row["method"]),
         "total": str(row["total"] or ZERO), "count": row["count"]}
        for row in qs.values("method").annotate(total=Sum("amount"), count=Count("id")).order_by("-total")
    ]

    by_cashier = {}
    for p in qs:
        key = p.recorded_by_id
        row = by_cashier.setdefault(key, {
            "user_id": str(key) if key else None, "name": _name(p.recorded_by) or "Unknown",
            "total": ZERO, "cash": ZERO, "count": 0,
        })
        row["total"] += p.amount
        row["count"] += 1
        if p.method == PaymentMethod.CASH:
            row["cash"] += p.amount
    cashiers = sorted(by_cashier.values(), key=lambda r: r["total"], reverse=True)
    for row in cashiers:
        row["total"], row["cash"] = str(row["total"]), str(row["cash"])

    mine_total, mine_cash, mine_count = _totals(qs.filter(recorded_by=user))
    handover = CashHandover.objects.filter(handed_by=user, shift_date=day, is_deleted=False).first()

    return {
        "date": day.isoformat(),
        "currency": "UGX",
        "total_receipts": str(total),
        "cash_collected": str(cash),
        "confirmed_total": str(confirmed),
        "pending_total": str(total - confirmed),
        "receipts_count": count,
        "by_method": by_method,
        "by_cashier": cashiers,
        "mine": {
            "total_receipts": str(mine_total),
            "cash_collected": str(mine_cash),
            "receipts_count": mine_count,
            "shift": _shift_json(shift_for(user, day)),
            "handover_id": str(handover.pk) if handover else None,
            "handover_reference": handover.reference_number if handover else None,
        },
        "payments": [
            {
                "id": str(p.pk),
                "received_at": p.received_at.isoformat(),
                "invoice": str(p.invoice_id),
                "invoice_reference": p.invoice.reference_number,
                "client_display": getattr(p.invoice.client, "display_name", ""),
                "method": p.method,
                "method_display": labels.get(p.method, p.method),
                "amount": str(p.amount),
                "receipt_number": p.receipt_number or "",
                "confirmed": p.confirmed_at is not None,
                "recorded_by_name": _name(p.recorded_by),
            }
            for p in qs.order_by("-received_at")
        ],
    }


def _shift_json(shift):
    return {
        "clock_in": shift["clock_in"].strftime("%H:%M") if shift["clock_in"] else None,
        "clock_out": shift["clock_out"].strftime("%H:%M") if shift["clock_out"] else None,
        "shift_minutes": shift["shift_minutes"],
        "clocked_in": shift["clocked_in"],
    }


@transaction.atomic
def create_handover(*, handed_by, shift_date, amount_handed_over, actor, notes=""):
    """Record that ``handed_by`` handed over ``amount_handed_over`` for the shift.

    Raises CashHandoverRefused for a future date, a negative amount or a
    second handover for the same cashier and day."""
    if shift_date > timezone.localdate():
        raise CashHandoverRefused(message="A handover cannot be for a future day.")
    if amount_handed_over < 0:
        raise CashHandoverRefused(message="The amount handed over cannot be negative.")
    existing = CashHandover.objects.filter(handed_by=handed_by, shift_date=shift_date, is_deleted=False).first()
    if existing is not None:
        raise CashHandoverRefused(
            message=f"{_name(handed_by)} already handed over for {shift_date:%d %b %Y} ({existing.reference_number}).",
        )

    total, cash, count = _totals(_payments_on(shift_date, recorded_by=handed_by))
    shift = shift_for(handed_by, shift_date)
    try:
        handover = CashHandover.objects.create(
            reference_number=generate_reference_number("HND", CashHandover),
            handed_by=handed_by,
            shift_date=shift_date,
            clock_in=shift["clock_in"],
            clock_out=shift["clock_out"],
            shift_minutes=shift["shift_minutes"],
            cash_collected=cash,
            total_receipts=total,
            receipts_count=count,
            amount_handed_over=amount_handed_over,
            variance=amount_handed_over - cash,
            notes=notes or "",
            created_by=actor,
            updated_by=actor,
        )
    except IntegrityError:
        raise CashHandoverRefused(message=f"{_name(handed_by)} already handed over for {shift_date:%d %b %Y}.")

    record_audit_log(
        actor=actor,
        action="cash_handover.submitted",
        entity="finance.CashHandover",
        entity_id=handover.pk,
        extra={
            "handed_by": str(handed_by.pk),
            "shift_date": str(shift_date),
            "cash_collected": str(cash),
            "amount_handed_over": str(amount_handed_over),
            "variance": str(handover.variance),
        },
    )
    return handover


def close_handover_shift(*, attendance):
    """Put the final clock-out and duration on the shift's handover.

    Cashiers hand over while signed in and are clocked out when they sign
    out, so the handover is filed before the shift ends."""
    CashHandover.objects.filter(
        handed_by=attendance.user_id, shift_date=attendance.date, is_deleted=False,
    ).update(
        clock_in=attendance.check_in,
        clock_out=attendance.check_out,
        shift_minutes=attendance.worked_minutes,
        updated_at=timezone.now(),
    )


@transaction.atomic
def receive_handover(*, handover_id, actor, notes=""):
    """Acknowledge a handover. The cashier cannot receive their own."""
    handover = CashHandover.objects.select_for_update().filter(pk=handover_id, is_deleted=False).first()
    if handover is None:
        raise CashHandoverNotFound()
    if handover.status == CashHandoverStatus.RECEIVED:
        raise CashHandoverRefused(message="This handover has already been received.")
    if handover.handed_by_id == actor.pk:
        raise CashHandoverRefused(message="You cannot receive your own cash handover.")
    handover.status = CashHandoverStatus.RECEIVED
    handover.received_by = actor
    handover.received_at = timezone.now()
    if notes:
        handover.notes = f"{handover.notes}\nReceived: {notes}".strip()
    handover.updated_by = actor
    handover.save(update_fields=["status", "received_by", "received_at", "notes", "updated_by", "updated_at"])
    record_audit_log(
        actor=actor,
        action="cash_handover.received",
        entity="finance.CashHandover",
        entity_id=handover.pk,
        extra={"amount_handed_over": str(handover.amount_handed_over)},
    )
    return handover


__all__ = ["close_handover_shift", "create_handover", "day_collections", "receive_handover", "shift_for"]
