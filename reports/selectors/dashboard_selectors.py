"""
reports/selectors/dashboard_selectors.py
========================================

Read-only aggregates behind the role dashboards.

``dashboard_overview(user, days)`` returns one payload with a section
per area of the station. A section is only built when the user holds
the capability that already guards that area's own pages, so the
dashboard never shows more than the user could open elsewhere:

    todos     each item only if the user may act at that step
    me        always: the user's own requisitions, leave, slots, inbox
    finance   finance.view
    clients   client.view
    sales     enrollment.view
    programs  airtime.view_all, program.approve, program.create or airtime.schedule
    hr        hr.view_staff

Money is returned as floats (UGX, whole shillings) because it only feeds
charts and headline numbers; the ledgers keep exact decimals.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from core.access import effective_capabilities

ALLOWED_PERIODS = (1, 7, 30, 90)
DEFAULT_PERIOD = 7

PROGRAM_VIEW_CAPS = ("airtime.view_all", "program.approve", "program.create", "airtime.schedule")


# =============================================================================
# Helpers
# =============================================================================

def clamp_period(raw):
    try:
        days = int(raw)
    except (TypeError, ValueError):
        return DEFAULT_PERIOD
    return days if days in ALLOWED_PERIODS else DEFAULT_PERIOD


def _bounds(days, *, offset=0):
    """Aware [start, end) covering ``days`` whole local days ending today,
    shifted back ``offset`` periods (offset=1 is the previous period)."""
    today = timezone.localdate()
    last = today - timedelta(days=days * offset)
    first = last - timedelta(days=days - 1)
    start = timezone.make_aware(datetime.combine(first, time.min))
    end = timezone.make_aware(datetime.combine(last + timedelta(days=1), time.min))
    return first, last, start, end


def _day_list(first, days):
    return [first + timedelta(days=i) for i in range(days)]


def _f(value):
    return float(value or 0)


def _sum(qs, field="amount"):
    return qs.aggregate(t=Sum(field))["t"] or Decimal("0")


def _by_day(qs, field, value=None):
    """{date: number} grouped on the local date of ``field``."""
    rows = qs.annotate(day=TruncDate(field)).values("day")
    if value:
        rows = rows.annotate(v=Sum(value))
    else:
        rows = rows.annotate(v=Count("id"))
    return {r["day"]: r["v"] or 0 for r in rows}


def _person(user):
    if user is None:
        return ""
    return user.get_full_name() or user.username


def _client_name(client):
    if client is None:
        return "Unknown client"
    return getattr(client, "display_name", None) or str(client)


# =============================================================================
# To-dos: what is waiting on this user
# =============================================================================

def _todos(user, caps):
    from finance.models import Invoice, Payment, PurchaseOrder, PurchaseOrderStatus
    from finance.models.refund_model import Refund, RefundStatus
    from finance.constants import InvoiceStatus
    from hr.constants import LeaveStatus
    from hr.models import Leave
    from products.models import Enrollment, EnrollmentStatus
    from programs.constants import ClearanceStatus, CustomerConfirmationStatus
    from programs.models import AirtimeSlot, Program
    from core.constants.choices import ApprovalStatus
    from requisitions.constants import RequisitionStatus
    from requisitions.models import Requisition

    now = timezone.now()
    today = timezone.localdate()
    items = []

    def add(key, label, cap, qs, route, tone="amber", hint=""):
        if cap in caps:
            items.append({"key": key, "label": label, "count": qs.count(), "route": route, "tone": tone, "hint": hint})

    reqs = Requisition.objects.all()
    add("requisitions_review", "Requisitions to review", "requisition.review",
        reqs.filter(status__in=[RequisitionStatus.SUBMITTED, RequisitionStatus.UNDER_FINANCE_REVIEW]),
        "/requisitions", hint="Finance check")
    add("requisitions_approve", "Requisitions to approve", "requisition.approve",
        reqs.filter(status=RequisitionStatus.SENT_TO_STATION_MANAGER), "/requisitions", hint="Station Manager step")
    add("requisitions_authorize", "Requisitions to authorise", "requisition.authorize_payment",
        reqs.filter(status=RequisitionStatus.SENT_TO_DIRECTOR), "/requisitions", hint="Director step")
    add("requisitions_pay", "Requisitions to pay", "requisition.execute_payment",
        reqs.filter(status=RequisitionStatus.AUTHORIZED), "/requisitions", tone="red", hint="Authorised, not yet paid")

    pos = PurchaseOrder.objects.all()
    add("po_review", "Purchase orders to review", "finance.record",
        pos.filter(status=PurchaseOrderStatus.PENDING), "/finance/purchase-orders")
    add("po_authorize", "Purchase orders to authorise", "finance.authorize",
        pos.filter(status=PurchaseOrderStatus.INVOICED), "/finance/purchase-orders")
    add("po_receive", "Purchase orders awaiting payment", "finance.record",
        pos.filter(status__in=[PurchaseOrderStatus.AUTHORIZED, PurchaseOrderStatus.CASH_APPROVED]),
        "/finance/purchase-orders", tone="neutral")

    add("payments_confirm", "Payments to confirm", "finance.confirm_payment",
        Payment.objects.filter(confirmed_at__isnull=True), "/finance/payments")
    add("invoices_overdue", "Overdue invoices to follow up", "finance.issue_invoice",
        Invoice.objects.filter(
            Q(status=InvoiceStatus.OVERDUE)
            | Q(status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIAL], due_at__lt=today)
        ), "/reports/receivables", tone="red")

    refunds = Refund.objects.all()
    add("refunds_approve", "Refunds to approve", "finance.approve_refund",
        refunds.filter(status=RefundStatus.PENDING).exclude(requested_by=user), "/finance/refunds")
    add("refunds_authorize", "Refunds to authorise", "finance.authorize_refund",
        refunds.filter(status=RefundStatus.APPROVED).exclude(requested_by=user), "/finance/refunds")
    add("refunds_process", "Refunds to pay out", "finance.process_refund",
        refunds.filter(status=RefundStatus.AUTHORIZED).exclude(requested_by=user), "/finance/refunds")

    from products.selectors import with_airtime_paid

    enr = Enrollment.objects.all()
    add("enrollments_confirm", "Bookings to confirm", "enrollment.confirm",
        enr.filter(status__in=[EnrollmentStatus.RECEIVED, EnrollmentStatus.PROCESSED]).exclude(enrolled_by=user),
        "/enrollment")
    add("enrollments_schedule", "Bookings to schedule", "airtime.schedule",
        with_airtime_paid(enr).filter(status=EnrollmentStatus.READY_FOR_SCHEDULING, airtime_paid=True),
        "/scheduler-dashboard")

    add("programs_approve", "Programs to approve", "program.approve",
        Program.objects.filter(approval_status=ApprovalStatus.PENDING), "/programs")
    slots = AirtimeSlot.objects.all()
    add("slots_clear", "Airtime slots to clear", "airtime.clear",
        slots.filter(clearance_status=ClearanceStatus.PENDING, scheduled_start__gte=now - timedelta(days=1)),
        "/airtime")
    add("showlogs_confirm", "Aired slots awaiting customer confirmation", "showlog.confirm",
        slots.filter(completion_logged_at__isnull=False,
                     customer_confirmation_status=CustomerConfirmationStatus.PENDING),
        "/show-logs", tone="neutral")

    add("leaves_approve", "Leave requests to decide", "hr.approve_leave",
        Leave.objects.filter(status=LeaveStatus.PENDING).exclude(user=user), "/hr/leaves")

    # Presenters: own slots that have ended but were not logged as aired.
    own_unlogged = slots.filter(presenter=user, scheduled_end__lt=now, completion_logged_at__isnull=True,
                                scheduled_end__gte=now - timedelta(days=14)).exclude(
                                    clearance_status=ClearanceStatus.BLOCKED)
    if slots.filter(presenter=user).exists():
        items.append({"key": "my_slots_log", "label": "My slots to mark as aired", "count": own_unlogged.count(),
                      "route": "/presenter", "tone": "red", "hint": "Ended in the last 14 days"})
    return items


# =============================================================================
# Sections
# =============================================================================

def _me(user, days):
    from hr.constants import LeaveStatus
    from hr.models import Leave
    from notifications.models import Notification
    from programs.models import AirtimeSlot
    from requisitions.constants import RequisitionStatus
    from requisitions.models import Requisition

    now = timezone.now()
    today = timezone.localdate()
    day_start = timezone.make_aware(datetime.combine(today, time.min))
    day_end = day_start + timedelta(days=1)
    week_end = day_end + timedelta(days=7)
    closed = [RequisitionStatus.CLOSED, RequisitionStatus.PAYMENT_PROCESSED,
              RequisitionStatus.DECLINED_BY_DIRECTOR, RequisitionStatus.DRAFT]
    declined = [s for s in RequisitionStatus.values if "declined" in s]

    my_reqs = Requisition.objects.filter(requester=user)
    my_slots = AirtimeSlot.objects.filter(presenter=user)
    upcoming = (my_slots.filter(scheduled_start__gte=now, scheduled_start__lt=week_end)
                .select_related("program", "client").order_by("scheduled_start")[:6])
    return {
        "requisitions_open": my_reqs.exclude(status__in=closed + declined).count(),
        "requisitions_drafts": my_reqs.filter(status=RequisitionStatus.DRAFT).count(),
        "leave_pending": Leave.objects.filter(user=user, status=LeaveStatus.PENDING).count(),
        "on_leave_today": Leave.objects.filter(user=user, status=LeaveStatus.APPROVED,
                                               start_date__lte=today, end_date__gte=today).exists(),
        "unread_notifications": Notification.objects.filter(recipient=user, is_read=False).count(),
        "slots_today": my_slots.filter(scheduled_start__gte=day_start, scheduled_start__lt=day_end).count(),
        "slots_week": my_slots.filter(scheduled_start__gte=now, scheduled_start__lt=week_end).count(),
        "slots_aired_period": my_slots.filter(completion_logged_at__gte=_bounds(days)[2]).count(),
        "upcoming_slots": [
            {
                "id": str(s.pk),
                "program": s.program.name if s.program_id else "",
                "client": _client_name(s.client) if s.client_id else "",
                "start": s.scheduled_start,
                "end": s.scheduled_end,
                "cleared": s.clearance_status == "cleared",
            }
            for s in upcoming
        ],
    }


def _finance(days):
    from core.constants.choices import PaymentMethod
    from finance.constants import ExpenseCategory, InvoiceStatus
    from finance.models import Expense, Invoice, Payment
    from reports.selectors.ledger_selectors import payables_report, receivables_report

    first, last, start, end = _bounds(days)
    pfirst, plast, pstart, pend = _bounds(days, offset=1)

    confirmed = Payment.objects.filter(confirmed_at__isnull=False)
    pay_now = confirmed.filter(confirmed_at__gte=start, confirmed_at__lt=end)
    pay_prev = confirmed.filter(confirmed_at__gte=pstart, confirmed_at__lt=pend)
    exp_now = Expense.objects.filter(incurred_on__gte=first, incurred_on__lte=last)
    exp_prev = Expense.objects.filter(incurred_on__gte=pfirst, incurred_on__lte=plast)

    revenue, revenue_prev = _sum(pay_now), _sum(pay_prev)
    expenses, expenses_prev = _sum(exp_now), _sum(exp_prev)

    rev_by_day = _by_day(pay_now, "confirmed_at", "amount")
    exp_by_day = {r["incurred_on"]: r["v"] for r in exp_now.values("incurred_on").annotate(v=Sum("amount"))}
    series = [
        {"date": d.isoformat(), "revenue": _f(rev_by_day.get(d)), "expenses": _f(exp_by_day.get(d))}
        for d in _day_list(first, days)
    ]

    method_labels = dict(PaymentMethod.choices)
    methods = [
        {"key": r["method"], "label": method_labels.get(r["method"], r["method"] or "Other"),
         "total": _f(r["t"]), "count": r["n"]}
        for r in pay_now.values("method").annotate(t=Sum("amount"), n=Count("id")).order_by("-t")
    ]
    cat_labels = dict(ExpenseCategory.choices)
    categories = [
        {"key": r["category"], "label": cat_labels.get(r["category"], r["category"] or "Other"), "total": _f(r["t"])}
        for r in exp_now.values("category").annotate(t=Sum("amount")).order_by("-t")
    ]
    top_clients = [
        {"name": r["invoice__client__company_name"] or " ".join(
            filter(None, [r["invoice__client__first_name"], r["invoice__client__last_name"]])) or "Unknown client",
         "total": _f(r["t"])}
        for r in pay_now.values("invoice__client", "invoice__client__company_name",
                                "invoice__client__first_name", "invoice__client__last_name")
        .annotate(t=Sum("amount")).order_by("-t")[:5]
    ]
    recent = [
        {"id": str(p.pk), "receipt": p.receipt_number or p.reference_number or "",
         "client": _client_name(p.invoice.client) if p.invoice_id else "",
         "amount": _f(p.amount), "method": method_labels.get(p.method, p.method), "at": p.confirmed_at}
        for p in pay_now.select_related("invoice__client").order_by("-confirmed_at")[:6]
    ]

    rec = receivables_report()["summary"]
    pay = payables_report()["summary"]
    invoices = Invoice.objects.exclude(status=InvoiceStatus.DRAFT)
    return {
        "revenue": _f(revenue),
        "revenue_previous": _f(revenue_prev),
        "expenses": _f(expenses),
        "expenses_previous": _f(expenses_prev),
        "net": _f(revenue - expenses),
        "receivables": _f(rec["total"]),
        "receivables_overdue": _f(rec["overdue"]),
        "receivable_invoices": rec["invoice_count"],
        "receivable_buckets": {k: _f(v) for k, v in rec["buckets"].items()},
        "payables": _f(pay["total"]),
        "invoices_issued": invoices.filter(issued_at__gte=start, issued_at__lt=end).count(),
        "invoices_paid": invoices.filter(paid_at__gte=start, paid_at__lt=end).count(),
        "payments_unconfirmed": Payment.objects.filter(confirmed_at__isnull=True).count(),
        "payments_unconfirmed_amount": _f(_sum(Payment.objects.filter(confirmed_at__isnull=True))),
        "series": series,
        "payment_methods": methods,
        "expense_categories": categories,
        "top_clients": top_clients,
        "recent_payments": recent,
    }


def _clients(days):
    from clients.constants import ClientStatus, ClientType
    from clients.models import Client

    first, _, start, end = _bounds(days)
    _, _, pstart, pend = _bounds(days, offset=1)
    qs = Client.objects.all()
    new_by_day = _by_day(qs.filter(created_at__gte=start, created_at__lt=end), "created_at")
    type_labels = dict(ClientType.choices)
    return {
        "total": qs.count(),
        "active": qs.filter(status=ClientStatus.ACTIVE).count(),
        "suspended": qs.exclude(status=ClientStatus.ACTIVE).count(),
        "new": qs.filter(created_at__gte=start, created_at__lt=end).count(),
        "new_previous": qs.filter(created_at__gte=pstart, created_at__lt=pend).count(),
        "by_type": [
            {"key": r["client_type"], "label": type_labels.get(r["client_type"], r["client_type"]), "count": r["n"]}
            for r in qs.values("client_type").annotate(n=Count("id")).order_by("-n")
        ],
        "series": [{"date": d.isoformat(), "value": new_by_day.get(d, 0)} for d in _day_list(first, days)],
        "recent": [
            {"id": str(c.pk), "name": _client_name(c), "code": c.client_code, "type": type_labels.get(c.client_type, ""),
             "created_at": c.created_at}
            for c in qs.order_by("-created_at")[:5]
        ],
    }


PIPELINE_ORDER = ("received", "processed", "confirmed", "ready_for_scheduling", "scheduled", "completed")
PIPELINE_LABELS = {
    "received": "Received", "processed": "Processed", "confirmed": "Confirmed",
    "ready_for_scheduling": "Ready to schedule", "scheduled": "Scheduled", "completed": "Completed",
}


def _sales(days):
    from products.models import Enrollment, EnrollmentStatus

    first, _, start, end = _bounds(days)
    _, _, pstart, pend = _bounds(days, offset=1)
    qs = Enrollment.objects.exclude(status=EnrollmentStatus.CANCELLED)
    in_period = qs.filter(created_at__gte=start, created_at__lt=end)
    by_status = dict(qs.values_list("status").annotate(n=Count("id")))
    by_day = _by_day(in_period, "created_at")
    booked = sum(e.total_bill for e in in_period.select_related("product"))
    return {
        "bookings": in_period.count(),
        "bookings_previous": qs.filter(created_at__gte=pstart, created_at__lt=pend).count(),
        "booked_value": round(booked, 2),
        "awaiting_confirmation": by_status.get("received", 0) + by_status.get("processed", 0),
        "ready_to_schedule": by_status.get("ready_for_scheduling", 0) + by_status.get("confirmed", 0),
        "pipeline": [{"key": k, "label": PIPELINE_LABELS[k], "count": by_status.get(k, 0)} for k in PIPELINE_ORDER],
        "series": [{"date": d.isoformat(), "value": by_day.get(d, 0)} for d in _day_list(first, days)],
    }


def _programs(days):
    from core.constants.choices import ApprovalStatus
    from programs.constants import ClearanceStatus, CustomerConfirmationStatus
    from programs.models import AirtimeSlot, Program

    now = timezone.now()
    first, _, start, end = _bounds(days)
    today_start = timezone.make_aware(datetime.combine(timezone.localdate(), time.min))
    today_end = today_start + timedelta(days=1)

    programs = Program.objects.all()
    by_approval = dict(programs.values_list("approval_status").annotate(n=Count("id")))
    slots = AirtimeSlot.objects.all()
    in_period = slots.filter(scheduled_start__gte=start, scheduled_start__lt=end)
    scheduled_by_day = _by_day(in_period, "scheduled_start")
    aired_by_day = _by_day(in_period.filter(completion_logged_at__isnull=False), "scheduled_start")
    presenters = (
        in_period.filter(presenter__isnull=False)
        .values("presenter__first_name", "presenter__last_name", "presenter__username")
        .annotate(n=Count("id")).order_by("-n")[:6]
    )
    upcoming = (slots.filter(scheduled_start__gte=now).select_related("program", "client", "presenter")
                .order_by("scheduled_start")[:8])
    aired = in_period.filter(completion_logged_at__isnull=False).count()
    # A slot taken off air was not meant to run, so it is neither due nor missed.
    past = in_period.filter(scheduled_end__lt=now).exclude(clearance_status=ClearanceStatus.BLOCKED)
    due = past.count()
    missed = past.filter(completion_logged_at__isnull=True).count()
    return {
        "programs_total": programs.count(),
        "programs_approved": by_approval.get(ApprovalStatus.APPROVED, 0),
        "programs_pending": by_approval.get(ApprovalStatus.PENDING, 0),
        "programs_rejected": by_approval.get("rejected", 0),
        "slots_period": in_period.count(),
        "slots_today": slots.filter(scheduled_start__gte=today_start, scheduled_start__lt=today_end).count(),
        "slots_aired": aired,
        "slots_missed": missed,
        "on_air_rate": round((due - missed) * 100 / due) if due else None,
        "slots_uncleared": slots.filter(scheduled_start__gte=now, clearance_status=ClearanceStatus.PENDING).count(),
        "awaiting_customer": slots.filter(completion_logged_at__isnull=False,
                                          customer_confirmation_status=CustomerConfirmationStatus.PENDING).count(),
        "series": [
            {"date": d.isoformat(), "scheduled": scheduled_by_day.get(d, 0), "aired": aired_by_day.get(d, 0)}
            for d in _day_list(first, days)
        ],
        "presenters": [
            {"name": " ".join(filter(None, [p["presenter__first_name"], p["presenter__last_name"]]))
                     or p["presenter__username"], "slots": p["n"]}
            for p in presenters
        ],
        "upcoming": [
            {"id": str(s.pk), "program": s.program.name if s.program_id else "",
             "client": _client_name(s.client) if s.client_id else "",
             "presenter": _person(s.presenter), "start": s.scheduled_start,
             "cleared": s.clearance_status == ClearanceStatus.CLEARED}
            for s in upcoming
        ],
    }


def _hr(days):
    from accounts.models import User
    from hr.constants import AttendanceStatus, LeaveStatus, LeaveType
    from hr.models import Attendance, Leave

    today = timezone.localdate()
    first = today - timedelta(days=days - 1)
    staff = User.objects.filter(is_active_staff=True, is_superuser=False).exclude(role__name="client")
    headcount = staff.count()
    att_today = Attendance.objects.filter(date=today)
    present_today = att_today.filter(status__in=[AttendanceStatus.PRESENT, AttendanceStatus.LATE,
                                                 AttendanceStatus.HALF_DAY]).count()
    leave_today = Leave.objects.filter(status=LeaveStatus.APPROVED, start_date__lte=today, end_date__gte=today)
    att_rows = (Attendance.objects.filter(date__gte=first, date__lte=today)
                .values("date").annotate(present=Count("id", filter=Q(status__in=[
                    AttendanceStatus.PRESENT, AttendanceStatus.LATE, AttendanceStatus.HALF_DAY])),
                    late=Count("id", filter=Q(is_late=True) | Q(status=AttendanceStatus.LATE))))
    att_by_day = {r["date"]: r for r in att_rows}
    leave_labels = dict(LeaveType.choices)
    upcoming_leave = (Leave.objects.filter(status=LeaveStatus.APPROVED, end_date__gte=today)
                      .select_related("user").order_by("start_date")[:6])
    return {
        "headcount": headcount,
        "present_today": present_today,
        "late_today": att_today.filter(Q(is_late=True) | Q(status=AttendanceStatus.LATE)).count(),
        "not_clocked_in": max(headcount - att_today.count() - leave_today.count(), 0),
        "on_leave_today": leave_today.count(),
        "leave_pending": Leave.objects.filter(status=LeaveStatus.PENDING).count(),
        "by_department": [
            {"label": r["department__name"] or "No department", "count": r["n"]}
            for r in staff.values("department__name").annotate(n=Count("id")).order_by("-n")
        ],
        "attendance_series": [
            {"date": d.isoformat(), "present": att_by_day.get(d, {}).get("present", 0),
             "late": att_by_day.get(d, {}).get("late", 0)}
            for d in _day_list(first, days)
        ],
        "upcoming_leave": [
            {"id": str(lv.pk), "name": _person(lv.user), "type": leave_labels.get(lv.leave_type, lv.leave_type),
             "start": lv.start_date, "end": lv.end_date}
            for lv in upcoming_leave
        ],
    }


# =============================================================================
# Entry point
# =============================================================================

def dashboard_overview(user, days=DEFAULT_PERIOD):
    days = clamp_period(days)
    caps = effective_capabilities(user)
    first, last, _, _ = _bounds(days)
    data = {
        "period": {"days": days, "start": first, "end": last},
        "generated_at": timezone.now(),
        "todos": _todos(user, caps),
        "me": _me(user, days),
    }
    if "finance.view" in caps:
        data["finance"] = _finance(days)
    if "client.view" in caps:
        data["clients"] = _clients(days)
    if "enrollment.view" in caps:
        data["sales"] = _sales(days)
    if any(c in caps for c in PROGRAM_VIEW_CAPS):
        data["programs"] = _programs(days)
    if "hr.view_staff" in caps:
        data["hr"] = _hr(days)
    return data
