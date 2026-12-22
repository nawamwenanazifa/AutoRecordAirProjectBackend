"""
programs/selectors/program_selectors.py
=======================================

Read-side helpers for Program and ProgramCategory.

Pure functions — no writes, no audit. Writes go through
programs.services.program_service.
"""
from programs.models import Program, ProgramCategory


def list_programs(*, filters=None):
    """Return a filtered, eager-loaded Program queryset.

    Accepted filter keys:
        search           — substring match on name, description, category name
        category         — ProgramCategory UUID
        approval_status  — ApprovalStatus value
        frequency        — Frequency value
    """
    qs = Program.objects.select_related("category", "department", "producer", "presenter", "approved_by")

    if not filters:
        return qs

    if term := filters.get("search"):
        qs = qs.search(term)
    if category := filters.get("category"):
        qs = qs.for_category(category)
    if status := filters.get("approval_status"):
        qs = qs.filter(approval_status=status)
    if frequency := filters.get("frequency"):
        qs = qs.filter(frequency=frequency)

    return qs


def get_program(*, program_id):
    """Return one Program with related objects preloaded, or None."""
    return (
        Program.objects
        .select_related("category", "approved_by")
        .prefetch_related("presenter_assignments__presenter")
        .filter(pk=program_id)
        .first()
    )


def list_program_categories(*, active_only=True):
    """Return ProgramCategory rows, optionally filtered to active ones."""
    qs = ProgramCategory.objects.all()
    if active_only:
        qs = qs.filter(is_active=True)
    return qs


def get_program_category(*, category_id):
    """Return one ProgramCategory, or None."""
    return ProgramCategory.objects.filter(pk=category_id).first()