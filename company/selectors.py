"""
applications/company/selectors.py
=================================

Read-side helpers for the Company application.

Design rule
-----------
Every selector restricts to ``client_type == COMPANY``. Rows with
``client_type == INDIVIDUAL`` belong to the Client application and are
deliberately invisible here — a caller asking for a company should
never receive an individual's row.

All functions are pure: no writes, no audit, no side effects. Writes
live in ``services.py``.
"""
from django.db.models import Q

from clients.constants import ClientStatus, ClientType
from clients.models import Client


# =============================================================================
# INTERNAL HELPERS
# =============================================================================

def _companies_queryset():
    """Return the base queryset of company rows with eager-loaded
    relations.

    Centralised so every public selector uses the same filter and the
    same ``select_related``. If the definition of "a company row"
    changes, only this function needs updating.
    """
    return (
        Client.objects
        .filter(client_type=ClientType.COMPANY)
        .select_related("created_by", "updated_by")
    )


# =============================================================================
# PUBLIC SELECTORS
# =============================================================================

def list_companies(*, filters=None):
    """Return the company queryset, optionally filtered.

    Parameters
    ----------
    filters : dict, optional
        Accepted keys:
            status  — CompanyStatus value (active, suspended, blacklisted)
            search  — case-insensitive substring on company_name,
                      contact_person, or email

    Returns
    -------
    QuerySet of Client rows where client_type=COMPANY.
    """
    qs = _companies_queryset()

    if not filters:
        return qs

    if status := filters.get("status"):
        qs = qs.filter(status=status)

    if term := filters.get("search"):
        qs = qs.filter(
            Q(company_name__icontains=term)
            | Q(contact_person__icontains=term)
            | Q(email__icontains=term)
        )

    return qs


def get_company(*, company_id):
    """Return one company by ID, or None.

    A row that exists but has client_type=INDIVIDUAL returns None —
    it's not a company even if the caller has the right id. Callers
    should raise ``CompanyNotFound`` themselves when this returns None.
    """
    return _companies_queryset().filter(pk=company_id).first()


def active_companies():
    """All active companies.

    Convenience for downstream applications — the Membership
    application uses this to populate the "which company is booking?"
    dropdown."""
    return _companies_queryset().filter(status=ClientStatus.ACTIVE)


def companies_with_outstanding_balance():
    """Companies with at least one unpaid invoice.

    Returns a Company queryset (not an Invoice queryset) — the
    application speaks in companies. The ``distinct()`` prevents a
    company with three unpaid invoices from appearing three times.
    """
    return _companies_queryset().filter(
        invoices__status__in=[
            "issued", "partial", "overdue",
        ],
    ).distinct()


__all__ = [
    "active_companies",
    "companies_with_outstanding_balance",
    "get_company",
    "list_companies",
]