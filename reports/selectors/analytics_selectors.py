"""
reports/selectors/analytics_selectors.py
========================================

The "Reporting & Analytics" of spec section 2.F, for one period:

    programs scheduled per day and per week, airtime utilization,
    presenter activity, department performance, top programs, top
    clients, monthly revenue growth and department cost vs revenue

Money follows the rules of audit_selectors (confirmed payments less
refunds), so these figures agree with the audit-ready reports.
"""
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth, TruncWeek
from django.utils import timezone

from accounts.models import Department
from hr.models import Attendance
from programs.models import AirtimeSlot
from reports.selectors.audit_selectors import ZERO, _by_department, _by_program, _in_period, _money, _sums
from reports.selectors.operational_selectors import airtime_utilization

TOP = 10
TREND_MONTHS = 12


def _start_of(day):
    return timezone.make_aware(datetime.combine(day, time.min))


def _scheduled(slots, trunc):
    """Slots and different programs on air per day or per week."""
    rows = (
        slots.annotate(on=trunc("scheduled_start")).values("on")
        .annotate(slots=Count("id"), programs=Count("program", distinct=True)).order_by("on")
    )
    return [
        {"date": r["on"].date() if isinstance(r["on"], datetime) else r["on"],
         "slots": r["slots"], "programs": r["programs"]}
        for r in rows
    ]


def _presenter_activity(slots):
    people = {}
    rows = slots.filter(presenter__isnull=False).values_list(
        "presenter_id", "presenter__first_name", "presenter__last_name", "presenter__username",
        "scheduled_start", "scheduled_end", "completion_logged_at",
    )
    for pk, first, last, username, starts, ends, aired_at in rows:
        person = people.setdefault(pk, {"name": f"{first} {last}".strip() or username, "slots": 0, "aired": 0, "seconds": 0})
        person["slots"] += 1
        person["seconds"] += (ends - starts).total_seconds()
        person["aired"] += bool(aired_at)
    return [
        {"presenter_id": str(pk), "name": p["name"], "slots": p["slots"], "aired": p["aired"],
         "minutes": round(p["seconds"] / 60, 1)}
        for pk, p in sorted(people.items(), key=lambda item: (-item[1]["slots"], item[1]["name"]))
    ]


def _department_performance(start, end):
    """Staff and attendance per department that has staff."""
    attendance = {
        r["user__department_id"]: r
        for r in Attendance.objects.filter(date__gte=start, date__lte=end).order_by()
        .values("user__department_id").annotate(
            records=Count("id"), late=Count("id", filter=Q(is_late=True)),
            leave=Count("id", filter=Q(status="on_leave")),
        )
    }
    departments = (
        Department.objects.filter(is_active=True)
        .annotate(people=Count("staff", filter=Q(staff__is_active_staff=True))).filter(people__gt=0).order_by("name")
    )
    rows = []
    for dept in departments:
        found = attendance.get(dept.pk, {})
        rows.append({
            "department_id": str(dept.pk), "name": dept.name, "staff": dept.people,
            "attendance": found.get("records", 0) - found.get("leave", 0),
            "late": found.get("late", 0), "leave": found.get("leave", 0),
        })
    return rows


def _top_clients(payments, refunds):
    names, totals = {}, defaultdict(lambda: ZERO)
    for sign, qs, path in ((1, payments, "invoice__client"), (-1, refunds, "payment__invoice__client")):
        rows = qs.values(
            pk=F(path), company=F(f"{path}__company_name"),
            first=F(f"{path}__first_name"), last=F(f"{path}__last_name"),
        ).annotate(total=Sum("amount"))
        for r in rows:
            names[r["pk"]] = r["company"] or f"{r['first'] or ''} {r['last'] or ''}".strip()
            totals[r["pk"]] += sign * r["total"]
    ranked = sorted(totals.items(), key=lambda item: (-item[1], names[item[0]]))
    return [
        {"client_id": str(pk), "name": names[pk], "revenue": _money(total)}
        for pk, total in ranked[:TOP] if total > 0
    ]


def _months_back(day, count):
    index = day.year * 12 + day.month - 1 - count
    return date(index // 12, index % 12 + 1, 1)


def _revenue_trend(end):
    """The twelve months up to ``end``, each with its growth over the
    month before (null when that month earned nothing)."""
    payments, refunds, _ = _in_period(_months_back(end, TREND_MONTHS), end)
    revenue = defaultdict(lambda: ZERO)
    for sign, qs, field in ((1, payments, "received_at"), (-1, refunds, "updated_at")):
        for month, total in _sums(qs, TruncMonth(field)).items():
            revenue[(month.year, month.month)] += sign * total
    rows = []
    for back in range(TREND_MONTHS - 1, -1, -1):
        month, before = _months_back(end, back), _months_back(end, back + 1)
        now, previous = revenue[(month.year, month.month)], revenue[(before.year, before.month)]
        growth = round(float((now - previous) / previous * Decimal(100)), 1) if previous > 0 else None
        rows.append({"month": month, "revenue": _money(now), "growth_pct": growth})
    return rows


def analytics(*, start, end):
    """All section 2.F reports between two dates, both inclusive."""
    payments, refunds, expenses = _in_period(start, end)
    after = _start_of(end + timedelta(days=1))
    slots = AirtimeSlot.objects.filter(scheduled_start__gte=_start_of(start), scheduled_start__lt=after).order_by()
    programs = [p for p in _by_program(payments, refunds) if p["program_id"] and Decimal(p["revenue"]) > 0]
    return {
        "start": start,
        "end": end,
        "currency": "UGX",
        "scheduled_per_day": _scheduled(slots, TruncDate),
        "scheduled_per_week": _scheduled(slots, TruncWeek),
        "airtime": airtime_utilization(start=_start_of(start), end=after),
        "presenters": _presenter_activity(slots),
        "departments": _department_performance(start, end),
        "top_programs": programs[:TOP],
        "top_clients": _top_clients(payments, refunds),
        "revenue_trend": _revenue_trend(end),
        "department_cost_vs_revenue": _by_department(payments, refunds, expenses),
    }


__all__ = ["analytics"]
