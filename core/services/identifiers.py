"""core/services/identifiers.py — reference-number generation shared
across modules (CLI-2026-000123, INV-2026-000901, REQ-2026-000045)."""
from datetime import date


def generate_reference_number(prefix: str, sequence: int, *, when: date | None = None) -> str:
    """`sequence` should come from a per-prefix per-year counter the
    caller maintains (e.g. `Model.all_objects.filter(created_at__year=...).count() + 1`
    for this volume of records)."""
    when = when or date.today()
    return f"{prefix}-{when.year}-{sequence:06d}"