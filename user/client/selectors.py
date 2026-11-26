"""
applications/client/selectors.py
================================

Read-side helpers for the Client application.

Design rule
-----------
Every selector restricts to ``client_type == INDIVIDUAL``. Rows with
``client_type == COMPANY`` belong to the Company application and are
deliberately invisible here.

All functions are pure: no writes, no audit, no side effects. Writes
live in ``services.py``.
"""
from django.db.models import Q

from clients.constants import ClientStatus, ClientType
from clients.models import Client


# =============================================================================
# INTERNAL HELPERS
# =============================================================================

def _clients_queryset():
    """Return the base queryset of individual-client rows with
    eager-loaded relations.

    Centralised so every public selector uses the same filter and
    the same ``select_related``. If the definition of "an individual
    client row" changes, only this function needs updating."""
    return (
        Client.objects
        .filter(client_type=ClientType.INDIVIDUAL)
        .select_related("created_by", "updated_by")
    )


# =============================================================================
# PUBLIC SELECTORS
# =============================================================================

def list_clients(*, filters=None):
    """Return the individual-client queryset, optionally filtered.

    Parameters
    ----------
    filters : dict, optional
        Accepted keys:
            status  — IndividualStatus value (active, suspended, blacklisted)
            search  — case-insensitive substring on first_name, last_name,
                      email, or phone_number

    Returns
    -------
    QuerySet of Client rows where client_type=INDIVIDUAL.
    """
    qs = _clients_queryset()

    if not filters:
        return qs

    if status := filters.get("status"):
        qs = qs.filter(status=status)

    if term := filters.get("search"):
        qs = qs.filter(
            Q(first_name__icontains=term)
            | Q(last_name__icontains=term)
            | Q(email__icontains=term)
            | Q(phone_number__icontains=term)
        )

    return qs


def get_client(*, client_id):
    """Return one individual client by ID, or None.

    A row that exists but has client_type=COMPANY returns None — it's
    not an individual client even if the caller has the right id.
    Callers should raise ``ClientNotFound`` themselves when this
    returns None."""
    return _clients_queryset().filter(pk=client_id).first()


def active_clients():
    """All active individual clients.

    Convenience for downstream applications — the Membership
    application uses this to populate the "which client is booking?"
    dropdown."""
    return _clients_queryset().filter(status=ClientStatus.ACTIVE)


def clients_with_outstanding_balance():
    """Individual clients with at least one unpaid invoice.

    Returns a Client queryset (not an Invoice queryset) — the
    application speaks in clients. The ``distinct()`` prevents a
    client with three unpaid invoices from appearing three times."""
    return _clients_queryset().filter(
        invoices__status__in=["issued", "partial", "overdue"],
    ).distinct()


__all__ = [
    "active_clients",
    "clients_with_outstanding_balance",
    "get_client",
    "list_clients",
]