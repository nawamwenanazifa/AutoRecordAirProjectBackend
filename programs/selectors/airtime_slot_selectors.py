"""
programs/selectors/airtime_slot_selectors.py
============================================

Read-side helpers for AirtimeSlot.
"""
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
    qs = AirtimeSlot.objects.select_related(
        "program", "client", "presenter", "cleared_by", "completed_by",
    )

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


def get_airtime_slot(*, slot_id):
    """Return one AirtimeSlot with related objects preloaded, or None."""
    return (
        AirtimeSlot.objects
        .select_related("program", "client", "presenter", "cleared_by", "completed_by")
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
        .select_related("program", "client")
    )