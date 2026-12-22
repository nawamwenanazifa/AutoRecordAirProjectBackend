"""Reading a reporting period from a request's query string."""
from django.utils.dateparse import parse_date
from rest_framework.exceptions import ValidationError


def _date(request, name):
    raw = request.query_params.get(name)
    if not raw:
        return None
    try:
        value = parse_date(raw)
    except ValueError:  # well formed but impossible, e.g. 2026-02-30
        value = None
    if value is None:
        raise ValidationError({name: "Use a date in the form YYYY-MM-DD."})
    return value


def parse_period(request):
    """``?start=`` and ``?end=`` as dates, both inclusive; None when absent."""
    start, end = _date(request, "start"), _date(request, "end")
    if start and end and end < start:
        raise ValidationError({"end": "Must be on or after the start date."})
    return start, end


__all__ = ["parse_period"]
