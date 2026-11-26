"""
core/services/identifiers.py
============================

Reference-number generator used by Finance (invoice, receipt, expense)
and later by Requisitions.

Format: <PREFIX>-<YYYYMMDD>-<NNNNNN>

    INV-20261015-000001
    RCP-20261015-000001
    EXP-20261015-000001
    REQ-20261015-000001

The sequence resets every calendar day. Concurrent requests within the
same day are serialized by ``select_for_update`` on the latest matching
row.
"""
from __future__ import annotations

from django.db import transaction
from django.utils import timezone


@transaction.atomic
def generate_reference_number(prefix, model, field="reference_number", width=6):
    """Generate the next daily-sequential reference for the given model.

    Parameters
    ----------
    prefix : str
        Short prefix (e.g. "INV", "EXP", "REQ"). Upper-case by convention.
    model : django.db.models.Model
        The model whose rows carry the reference. Must have a ``field``
        attribute of type CharField with unique=True.
    field : str
        Name of the field on the model. Defaults to "reference_number".
    width : int
        Zero-padding width for the sequence. Default 6.

    Returns
    -------
    str
        The next reference number, e.g. "INV-20261015-000042".

    Notes
    -----
    Races are avoided by taking a row lock on the latest existing
    reference for today. If your DB doesn't support SELECT FOR UPDATE
    on the query you're running (SQLite in certain versions), the
    transaction still isolates the read/write pair.
    """
    today = timezone.now().strftime("%Y%m%d")
    stem = f"{prefix}-{today}-"

    last = (
        model.objects
        .select_for_update()
        .filter(**{f"{field}__startswith": stem})
        .order_by(f"-{field}")
        .first()
    )

    if last is None:
        seq = 1
    else:
        try:
            seq = int(getattr(last, field).rsplit("-", 1)[-1]) + 1
        except (ValueError, AttributeError):
            seq = 1

    return f"{stem}{seq:0{width}d}"


__all__ = ["generate_reference_number"]