"""
programs/services/airtime_booking_service.py
============================================

Schedules a whole booking in one step: the frequency, period, days, times
and duration are turned into individual airings, and either all of them
are saved or none are. The §2.E gates are the same as for a single slot,
with payment checked for every date the booking airs on.
"""
from __future__ import annotations

import calendar
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from core.exceptions import ValidationError
from core.services.audit import record_audit_log
from programs.constants import BookingFrequency, ClearanceStatus
from programs.exceptions import AirtimeOverlap, PaymentGateNotSatisfied
from programs.models import AirtimeBooking, AirtimeSlot
from programs.services.airtime_slot_service import (
    _assert_payment_confirmed,
    _primary_presenter_for,
    explain_payment_block,
    is_late_order_paid,
    mark_enrollment_scheduled,
    resolve_schedulable,
)

MAX_AIRINGS = 500


def airing_dates(*, frequency, period_start, period_end, weekdays=()):
    """The dates a booking airs on, in order.

    Weekly bookings air on the chosen weekdays, or on the weekday of the
    start date if none are chosen. Monthly bookings air on the start
    date's day of the month, or on the last day of a shorter month.
    """
    if frequency == BookingFrequency.ONCE:
        return [period_start]
    if frequency == BookingFrequency.MONTHLY:
        dates, month = [], period_start.year * 12 + period_start.month - 1
        while True:
            year, m = month // 12, month % 12 + 1
            day = min(period_start.day, calendar.monthrange(year, m)[1])
            current = period_start.replace(year=year, month=m, day=day)
            if current > period_end:
                return dates
            dates.append(current)
            month += 1
    days = [period_start + timedelta(days=i) for i in range((period_end - period_start).days + 1)]
    if frequency == BookingFrequency.WEEKLY:
        wanted = set(weekdays) or {period_start.weekday()}
        days = [d for d in days if d.weekday() in wanted]
    return days


def _describe(starts):
    shown = ", ".join(timezone.localtime(s).strftime("%d %b %Y %H:%M") for s in starts[:3])
    more = len(starts) - 3
    return f"{shown} and {more} more" if more > 0 else shown


def _assert_presenter_free(windows, presenter):
    if presenter is None:
        return
    taken = list(
        AirtimeSlot.objects
        .overlapping(windows[0][0], windows[-1][1], presenter=presenter)
        .values_list("scheduled_start", "scheduled_end")
    )
    clashes = [
        start for start, end in windows
        if any(t_start < end and t_end > start for t_start, t_end in taken)
    ]
    if clashes:
        name = presenter.get_full_name() or presenter.username
        raise AirtimeOverlap(message=(
            f"{name} already has another slot at: {_describe(clashes)}. Nothing was scheduled."
        ))


def _airings_ordered(enrollment):
    dates = airing_dates(
        frequency=enrollment.frequency,
        period_start=enrollment.booking_start,
        period_end=enrollment.booking_end,
    )
    return len(dates) * len(set(enrollment.times))


def _assert_order_can_move(windows, enrollment):
    """A paid order whose dates have passed may use new ones, but only
    future ones, and only for as many airings as were ordered."""
    past = [start for start, _ in windows if start < timezone.now()]
    if past:
        raise ValidationError(message=(
            f"These airings are already in the past: {_describe(past)}. Choose new dates or times."
        ))
    ordered = _airings_ordered(enrollment)
    left = max(ordered - enrollment.airtime_slots.filter(is_deleted=False).count(), 0)
    if len(windows) > left:
        raise ValidationError(message=(
            f"This order paid for {ordered} airings and has {left} left to schedule, "
            f"but this would schedule {len(windows)}. Choose fewer dates or times."
        ))


def _check_payment(windows, *, client, program, enrollment):
    """Every date must be paid for. Returns True if they are only covered
    because a paid order is moving to new dates."""
    unpaid, checked = [], {}
    for start, _ in windows:
        day = timezone.localtime(start).date()
        if day not in checked:
            try:
                _assert_payment_confirmed(client=client, scheduled_start=day, program=program)
                checked[day] = True
            except PaymentGateNotSatisfied as exc:
                if exc.code == "PAYMENT_GATE_NOT_CONFIGURED":
                    raise
                checked[day] = False
        if not checked[day]:
            unpaid.append(start)
    if unpaid and is_late_order_paid(enrollment=enrollment, program=program):
        _assert_order_can_move(windows, enrollment)
        return True
    if unpaid:
        raise PaymentGateNotSatisfied(message=(
            f"{explain_payment_block(client=client, program=program, enrollment=enrollment)} "
            f"These airings are not paid for: {_describe(unpaid)}. Nothing was scheduled."
        ).strip())
    return False


@transaction.atomic
def book_airtime(
    *,
    program_id,
    client_id,
    frequency,
    period_start,
    period_end,
    times,
    duration_seconds,
    weekdays=(),
    presenter=None,
    ad_copy="",
    instructions="",
    enrollment_id=None,
    actor,
):
    """Schedule every airing of a booking and return the AirtimeBooking.

    ``times`` are ``datetime.time`` values in the station's time zone.

    Raises the same errors as ``create_airtime_slot``, plus
    ValidationError when the booking has no airings, too many, or
    airings that run into each other.
    """
    program, client, enrollment = resolve_schedulable(
        program_id=program_id, client_id=client_id, enrollment_id=enrollment_id,
    )

    if frequency == BookingFrequency.ONCE:
        period_end = period_start
    weekdays = sorted(set(weekdays)) if frequency == BookingFrequency.WEEKLY else []
    times = sorted(set(times))
    dates = airing_dates(
        frequency=frequency, period_start=period_start, period_end=period_end, weekdays=weekdays,
    )
    count = len(dates) * len(times)
    if count == 0:
        raise ValidationError(message="No airings fall in this period. Check the dates, days and times.")
    if count > MAX_AIRINGS:
        raise ValidationError(message=(
            f"This would schedule {count} airings. The most in one booking is {MAX_AIRINGS}; "
            "shorten the period and book the rest separately."
        ))

    length = timedelta(seconds=duration_seconds)
    windows = []
    for day in dates:
        for at in times:
            start = timezone.make_aware(datetime.combine(day, at))
            if windows and windows[-1][1] > start:
                raise ValidationError(message=(
                    "The airings run into each other. Shorten the duration or move the times apart."
                ))
            windows.append((start, start + length))

    moved = _check_payment(windows, client=client, program=program, enrollment=enrollment)
    presenter = presenter or _primary_presenter_for(program)
    _assert_presenter_free(windows, presenter)

    booking = AirtimeBooking.objects.create(
        program=program,
        client=client,
        enrollment=enrollment,
        presenter=presenter,
        frequency=frequency,
        period_start=period_start,
        period_end=period_end,
        weekdays=weekdays,
        times=[t.strftime("%H:%M") for t in times],
        duration_seconds=duration_seconds,
        total_airings=count,
        instructions=instructions,
        created_by=actor,
        updated_by=actor,
    )
    AirtimeSlot.objects.bulk_create([
        AirtimeSlot(
            booking=booking,
            airing_number=number,
            program=program,
            client=client,
            enrollment=enrollment,
            presenter=presenter,
            scheduled_start=start,
            scheduled_end=end,
            ad_copy=ad_copy,
            clearance_status=ClearanceStatus.PENDING,
            created_by=actor,
            updated_by=actor,
        )
        for number, (start, end) in enumerate(windows, start=1)
    ])
    record_audit_log(
        actor=actor,
        action="airtime_booking.created",
        entity="programs.AirtimeBooking",
        entity_id=booking.pk,
        extra={
            "program_id": str(program.pk),
            "client_id": str(client.pk),
            "enrollment_id": enrollment.pk if enrollment else None,
            "frequency": frequency,
            "period_start": period_start.isoformat(),
            "period_end": period_end.isoformat(),
            "times": booking.times,
            "duration_seconds": duration_seconds,
            "airings": count,
        },
    )
    if moved:
        record_audit_log(
            actor=actor,
            action="airtime_booking.paid_order_moved",
            entity="programs.AirtimeBooking",
            entity_id=booking.pk,
            extra={
                "enrollment_id": enrollment.pk,
                "invoice": enrollment.invoice.reference_number,
                "paid_from": enrollment.invoice.period_start.isoformat(),
                "paid_to": enrollment.invoice.period_end.isoformat(),
                "new_from": period_start.isoformat(),
                "new_to": period_end.isoformat(),
                "airings": count,
            },
        )
    mark_enrollment_scheduled(enrollment, actor=actor)
    return booking


__all__ = ["MAX_AIRINGS", "airing_dates", "book_airtime"]
