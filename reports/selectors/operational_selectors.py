"""
reports/selectors/operational_selectors.py
==========================================

Operational reports (§2.F). Read-only aggregations over the
programs, airtime slots, HR, and attendance tables.
"""
from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from hr.models import Attendance, Leave
from programs.models import AirtimeSlot, PresenterAssignment, Program


def programs_scheduled_per_period(*, start, end):
    """Programs scheduled per day/week/month over a date range.

    Returns a list of dicts: [{"date": ..., "count": ...}, ...].
    The granularity is chosen by the caller passing a `period` kwarg
    later; for now this returns per-day counts.
    """
    qs = (
        AirtimeSlot.objects
        .filter(scheduled_start__gte=start, scheduled_start__lte=end)
        .extra(select={"day": "DATE(scheduled_start)"})
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    )
    return list(qs)


def airtime_utilization(*, start, end):
    """Total minutes scheduled vs. total minutes available.

    Airtime is available 24/7 for this calculation; the caller may
    later add an operating-hours window and adjust the denominator.
    """
    slots = AirtimeSlot.objects.filter(
        scheduled_start__gte=start, scheduled_end__lte=end,
    )
    by_program = {}
    for name, starts, ends, aired_at in slots.values_list(
        "program__name", "scheduled_start", "scheduled_end", "completion_logged_at",
    ):
        row = by_program.setdefault(name, {"program": name, "slots": 0, "scheduled": 0, "aired": 0})
        seconds = (ends - starts).total_seconds()
        row["slots"] += 1
        row["scheduled"] += seconds
        if aired_at:
            row["aired"] += seconds
    scheduled = sum(r["scheduled"] for r in by_program.values())
    aired = sum(r["aired"] for r in by_program.values())
    total_scheduled_minutes = int(scheduled // 60)

    period_minutes = int((end - start).total_seconds() // 60)

    return {
        "period_minutes": period_minutes,
        "scheduled_minutes": total_scheduled_minutes,
        "utilization_pct": (
            round(100 * total_scheduled_minutes / period_minutes, 2)
            if period_minutes else 0
        ),
        "aired_minutes": int(aired // 60),
        "slot_count": sum(r["slots"] for r in by_program.values()),
        "by_program": [
            {
                "program": r["program"], "slot_count": r["slots"],
                # One decimal: adverts often run for seconds.
                "scheduled_minutes": round(r["scheduled"] / 60, 1),
                "aired_minutes": round(r["aired"] / 60, 1),
            }
            for r in sorted(by_program.values(), key=lambda r: -r["scheduled"])
        ],
    }


def presenter_activity(*, start, end):
    """How many slots each presenter has, and their total minutes.

    Returns [{"presenter_id", "presenter_name", "slot_count"}, ...].
    """
    qs = (
        AirtimeSlot.objects
        .filter(
            scheduled_start__gte=start, scheduled_end__lte=end,
            presenter__isnull=False,
        )
        .values(
            "presenter_id",
            "presenter__first_name",
            "presenter__last_name",
        )
        .annotate(slot_count=Count("id"))
        .order_by("-slot_count")
    )
    return [
        {
            "presenter_id": row["presenter_id"],
            "presenter_name": (
                f"{row['presenter__first_name']} {row['presenter__last_name']}".strip()
                or str(row["presenter_id"])
            ),
            "slot_count": row["slot_count"],
        }
        for row in qs
    ]


def department_performance(*, start, end):
    """Staff, attendance and money by department over a period, for the
    "Department performance" report (§2.F). The money follows the same rules
    as the revenue by department report. A department with neither staff nor
    money is left out.
    """
    from accounts.models import Department
    from reports.selectors.audit_selectors import department_money

    def day(value):
        return timezone.localtime(value).date() if hasattr(value, "hour") else value

    money = {row["department_id"]: row for row in department_money(start=day(start), end=day(end))}
    none = {"revenue": "0.00", "expenses": "0.00", "net": "0.00"}
    results = []
    for dept in Department.objects.filter(is_active=True):
        staff_count = dept.staff.count()
        books = money.get(str(dept.pk), none)
        if not staff_count and books is none:
            continue
        attendance_qs = Attendance.objects.filter(
            user__department=dept,
            date__gte=start,
            date__lte=end,
        )
        results.append({
            "department_id": str(dept.pk),
            "department_name": dept.name,
            "staff_count": staff_count,
            "attendance_records": attendance_qs.count(),
            "late_count": attendance_qs.filter(is_late=True).count(),
            "leave_days": attendance_qs.filter(status="on_leave").count(),
            "revenue": books["revenue"],
            "expenses": books["expenses"],
            "net": books["net"],
        })
    return results


__all__ = [
    "airtime_utilization",
    "department_performance",
    "presenter_activity",
    "programs_scheduled_per_period",
]