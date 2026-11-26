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
    total_minutes = (
        AirtimeSlot.objects
        .filter(scheduled_start__gte=start, scheduled_end__lte=end)
        .aggregate(
            total=Count("id"),
        )
    )
    slots = AirtimeSlot.objects.filter(
        scheduled_start__gte=start, scheduled_end__lte=end,
    )
    total_scheduled_minutes = 0
    for slot in slots.only("scheduled_start", "scheduled_end").iterator():
        delta = slot.scheduled_end - slot.scheduled_start
        total_scheduled_minutes += int(delta.total_seconds() // 60)

    period_minutes = int((end - start).total_seconds() // 60)

    return {
        "period_minutes": period_minutes,
        "scheduled_minutes": total_scheduled_minutes,
        "utilization_pct": (
            round(100 * total_scheduled_minutes / period_minutes, 2)
            if period_minutes else 0
        ),
        "slot_count": slots.count(),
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
    """Attendance coverage by department over a period.

    Returns per-department: total staff, days with attendance, late
    count. Used for the "Department performance" report (§2.F).
    """
    from accounts.models import Department

    results = []
    for dept in Department.objects.filter(is_active=True):
        staff_count = dept.staff.count()
        if not staff_count:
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
        })
    return results


__all__ = [
    "airtime_utilization",
    "department_performance",
    "presenter_activity",
    "programs_scheduled_per_period",
]