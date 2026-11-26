"""
requisitions/selectors/requisition_selectors.py
===============================================

Read-side helpers for Requisition.
"""
from requisitions.models import Requisition


def list_requisitions(*, filters=None):
    """Return a filtered, eager-loaded Requisition queryset.

    Accepted filter keys:
        requester  — User UUID
        department — Department UUID
        status     — RequisitionStatus value
        search     — substring on number, description, justification
        open       — truthy to exclude terminal states
    """
    qs = Requisition.objects.select_related(
        "requester", "department",
        "finance_reviewer", "station_manager",
        "director", "payment_executed_by",
    )

    if not filters:
        return qs

    if requester := filters.get("requester"):
        qs = qs.by_requester(requester)
    if department := filters.get("department"):
        qs = qs.for_department(department)
    if status := filters.get("status"):
        qs = qs.by_status(status)
    if filters.get("open") in ("true", "True", True):
        qs = qs.open_requisitions()
    if term := filters.get("search"):
        qs = qs.search(term)

    return qs


def get_requisition(*, requisition_id):
    """Return one Requisition with everything the detail view needs.

    Preloads the full timeline: comments, status history, documents.
    """
    return (
        Requisition.objects
        .select_related(
            "requester", "department",
            "finance_reviewer", "station_manager",
            "director", "payment_executed_by",
        )
        .prefetch_related(
            "comments__author",
            "status_history__changed_by",
            "documents__uploaded_by",
        )
        .filter(pk=requisition_id)
        .first()
    )


def open_requisitions_for_approver(*, role_slug):
    """Return the queue of requisitions awaiting a given role.

    role_slug is one of 'finance', 'station_manager', 'director',
    'accountant'. The queryset method that matches is called.
    """
    base = Requisition.objects.select_related("requester", "department")

    mapping = {
        "finance": base.awaiting_finance,
        "station_manager": base.awaiting_station_manager,
        "director": base.awaiting_director,
        "accountant": base.awaiting_accountant,
    }

    method = mapping.get(role_slug)
    return method() if method else base.none()