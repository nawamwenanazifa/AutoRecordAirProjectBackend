"""
programs/selectors/airtime_slot_selectors.py
============================================

Read-side helpers for AirtimeSlot.
"""
from datetime import datetime, time, timedelta

from django.utils import timezone

from programs.constants import ClearanceStatus
from programs.models import AirtimeSlot


def list_airtime_slots(*, filters=None):
    """Return a filtered, eager-loaded AirtimeSlot queryset.

    Accepted filter keys:
        client           — Client UUID
        presenter        — User UUID
        clearance_status — ClearanceStatus value
        start            — inclusive lower bound on scheduled_start
        end              — inclusive upper bound on scheduled_end
    """
    qs = AirtimeSlot.objects.with_details()

    if not filters:
        return qs

    if client := filters.get("client"):
        qs = qs.for_client(client)
    if presenter := filters.get("presenter"):
        qs = qs.for_presenter(presenter)
    if status := filters.get("clearance_status"):
        qs = qs.filter(clearance_status=status)
    if start := filters.get("start"):
        qs = qs.filter(scheduled_start__gte=start)
    if end := filters.get("end"):
        qs = qs.filter(scheduled_end__lte=end)

    return qs


def on_air_state(slot, now):
    """Where one slot stands in the day's running order.

        aired      — logged as aired
        blocked    — taken off air
        uncleared  — not cleared yet, and there is still time to
        on_air     — cleared and its time is now
        upcoming   — cleared, later
        not_logged — its time passed and nobody logged it as aired
    """
    if slot.completion_logged_at is not None:
        return "aired"
    if slot.clearance_status == ClearanceStatus.BLOCKED:
        return "blocked"
    if slot.scheduled_end <= now:
        return "not_logged"
    if slot.clearance_status == ClearanceStatus.PENDING:
        return "uncleared"
    return "on_air" if slot.scheduled_start <= now else "upcoming"


def running_order(*, day):
    """Every slot on air on one local day, in order, including one that
    started the night before and runs past midnight."""
    start = timezone.make_aware(datetime.combine(day, time.min))
    end = timezone.make_aware(datetime.combine(day + timedelta(days=1), time.min))
    return (
        AirtimeSlot.objects.with_details()
        .filter(scheduled_start__lt=end, scheduled_end__gt=start)
        .order_by("scheduled_start", "scheduled_end")
    )


def get_airtime_slot(*, slot_id):
    """Return one AirtimeSlot with related objects preloaded, or None."""
    return (
        AirtimeSlot.objects
        .with_details()
        .filter(pk=slot_id)
        .first()
    )


def for_presenter(*, user_id):
    """Return the caller's assigned airtime slots (past and future).

    Used by the Presenter-facing view to enforce §4's 'View assigned
    programs only' restriction — a presenter sees only their own slots.
    """
    return (
        AirtimeSlot.objects
        .for_presenter(user_id)
        .with_details()
    )