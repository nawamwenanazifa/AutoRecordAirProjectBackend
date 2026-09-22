"""core/utils/dates.py — date helpers shared across financial and
requisition reporting (fiscal-year boundaries, etc.)."""
from django.utils import timezone


def current_financial_year() -> int:
    """AutoRecords Air's financial year is the calendar year — kept as
    its own function so a future fiscal-year-start-in-July change is
    a one-line edit here, not a grep across every module."""
    return timezone.now().year