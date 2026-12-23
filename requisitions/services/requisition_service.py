"""
requisitions/services/requisition_service.py
============================================

Draft management for Requisition.

This is the only place a requisition is created or edited. Once the
requisition has been submitted, the functions here refuse — the
workflow service takes over.

Duplicate detection (§8)
------------------------
A requisition is flagged as a duplicate when the SAME requester
submits a requisition with the SAME amount and an equivalent
description (case-insensitive exact match) within the last 24 hours.
This is deliberately narrow: a legitimate resubmission the next day
sails through. An accidental double-click does not.

The same amount and description from a COLLEAGUE within 7 days may be the
same purchase asked for twice, so the requester is told about it and has to
confirm that theirs is a different one.
"""
from __future__ import annotations

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from accounts.models import Department
from core.exceptions import ValidationError
from core.services.audit import record_audit_log
from core.services.identifiers import generate_reference_number
from core.utils.money import BASE_CURRENCY, in_ugx
from finance.services.requisition_ledger import running_budgets
from requisitions.constants import RequisitionAction, RequisitionStatus
from requisitions.exceptions import (
    DuplicateRequisition,
    PossibleDuplicateRequisition,
    RequisitionNotEditable,
    RequisitionNotFound,
)
from requisitions.models import Requisition


COLLEAGUE_WINDOW_DAYS = 7

# =============================================================================
# INTERNAL HELPERS
# =============================================================================

def _get_requisition(requisition_id):
    """Fetch a live requisition or raise RequisitionNotFound."""
    req = Requisition.objects.filter(pk=requisition_id).first()
    if req is None:
        raise RequisitionNotFound()
    return req


def _assert_draft(requisition):
    """Guard: only DRAFT requisitions may be edited.

    §5.A: "Cannot modify after approval stage." Applying the guard in
    one place means every edit path (the service here, and later any
    admin action) shares the rule."""
    if requisition.status != RequisitionStatus.DRAFT:
        raise RequisitionNotEditable()


def _check_duplicate(*, requester, amount, description, exclude_pk=None):
    """§8 duplicate detection.

    The 24-hour window is a heuristic, not a hard rule — it matches how
    real double-submissions happen (an accidental click, a browser
    retry) without blocking legitimate same-day resubmissions of a
    different request.

    exclude_pk is used when updating an existing requisition: the
    requisition being edited is not a duplicate of itself.
    """
    window_start = timezone.now() - timedelta(hours=24)
    qs = Requisition.objects.filter(
        requester=requester,
        amount_requested=amount,
        description__iexact=description.strip(),
        created_at__gte=window_start,
    )
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    if qs.exists():
        raise DuplicateRequisition()


def _check_colleague_duplicate(*, requester, amount, description):
    other = (
        Requisition.objects.filter(
            amount_requested=amount, description__iexact=description.strip(),
            created_at__gte=timezone.now() - timedelta(days=COLLEAGUE_WINDOW_DAYS),
        )
        .exclude(requester=requester).exclude(status=RequisitionStatus.DRAFT)
        .select_related("requester").order_by("-created_at").first()
    )
    if other is not None:
        name = other.requester.get_full_name() or other.requester.username
        raise PossibleDuplicateRequisition(message=(
            f"{name} already asked for this, for the same amount: {other.requisition_number}, "
            f"{timezone.localtime(other.created_at):%d %b %Y}. Go on only if yours is a different purchase."
        ))


def _resolve_budget(budget_id):
    if budget_id is None:
        return None
    budget = running_budgets().filter(pk=budget_id).first()
    if budget is None:
        raise ValidationError(message="Choose a budget that is approved and running.")
    return budget


def _resolve_department(department_id):
    """Resolve a department_id to a Department row, or None.

    Passing None is legal — department is optional. Passing a
    nonexistent id is treated as "no department" rather than an error;
    the requisition still exists, it's just not attached."""
    if department_id is None:
        return None
    return Department.objects.filter(pk=department_id).first()


# =============================================================================
# PUBLIC OPERATIONS
# =============================================================================

@transaction.atomic
def create_requisition(
    *,
    requester,
    category,
    description,
    justification,
    amount,
    actor,
    currency=BASE_CURRENCY,
    exchange_rate=None,
    department_id=None,
    budget_line="",
    budget_id=None,
    payee="",
    confirm_duplicate=False,
):
    """Create a requisition in DRAFT state.

    Parameters
    ----------
    requester : accounts.User
        The staff member the requisition is for. Usually equals actor,
        but HR Officer / Admin can create on behalf of someone else.
    category : RequisitionCategory value
        What the expense is for — the same categories Finance uses,
        because an authorized requisition produces an Expense.
    description, justification : str
        What and why. Both required by the spec (§4).
    amount : Decimal
        The amount being requested, in ``currency``.
    actor : accounts.User
        Who is performing the create. Goes into the audit trail.
    currency : str, optional
        Defaults to UGX. Any other needs ``exchange_rate``, and the
        amount is kept in UGX with the original beside it.
    department_id : UUID, optional
        Attaches the requisition to a department for reporting.
    budget_line : str, optional
        Free-text reference to a budget line, used when no budget is chosen.
    budget_id : UUID, optional
        The approved budget this is paid from (§4 "Budget Line").
    payee : str, optional
        Supplier or person to be paid; blank means the requester.

    Raises
    ------
    DuplicateRequisition — same amount + description within 24 hours.
    PossibleDuplicateRequisition — a colleague's, within 7 days, unless
        ``confirm_duplicate`` is set.

    Notes
    -----
    The reference number is generated here, not on save(), so the
    number is deterministic at the moment of creation and the audit
    log entry can carry it.
    """
    amount, original = in_ugx(amount, currency, exchange_rate)
    _check_duplicate(
        requester=requester, amount=amount, description=description,
    )
    if not confirm_duplicate:
        _check_colleague_duplicate(requester=requester, amount=amount, description=description)
    budget = _resolve_budget(budget_id)

    department = _resolve_department(department_id)
    reference = generate_reference_number(
        "REQ", Requisition, field="requisition_number",
    )

    req = Requisition.objects.create(
        requisition_number=reference,
        requester=requester,
        department=department,
        category=category,
        description=description.strip(),
        justification=justification.strip(),
        amount_requested=amount,
        currency=BASE_CURRENCY,
        **original,
        budget=budget,
        budget_line=budget.name[:100] if budget else budget_line,
        payee=(payee or "").strip(),
        status=RequisitionStatus.DRAFT,
        created_by=actor,
        updated_by=actor,
    )

    record_audit_log(
        actor=actor,
        action=RequisitionAction.CREATED,
        entity="requisitions.Requisition",
        entity_id=req.pk,
        extra={
            "requester_id": str(requester.pk),
            "amount": str(amount),
            "category": category,
        },
    )
    return req


UNCHANGED = object()


@transaction.atomic
def update_draft(
    *,
    requisition_id,
    actor,
    category=None,
    description=None,
    justification=None,
    amount=None,
    currency=None,
    exchange_rate=None,
    department_id=UNCHANGED,
    budget_line=None,
    budget_id=UNCHANGED,
    payee=None,
):
    """Update an existing DRAFT requisition. Only supplied fields change.

    The signature deliberately uses None as "leave unchanged" rather
    than requiring the caller to pass every field — this matches the
    PATCH semantics at the API layer. A department can be cleared, so
    for that one None means "no department".

    Raises
    ------
    RequisitionNotFound
    RequisitionNotEditable — status is not DRAFT, or not the actor's own.
    """
    req = _get_requisition(requisition_id)
    # Editing is the requester's right alone (§5.A).
    if req.requester_id != actor.pk:
        raise RequisitionNotEditable(message="Only the requester may edit this requisition.")
    _assert_draft(req)

    # Track which fields actually changed so the audit log records a
    # meaningful diff and the DB write is minimal.
    changed = []
    if amount is not None:
        amount, original = in_ugx(amount, currency or BASE_CURRENCY, exchange_rate)
        for field, value in original.items():
            if getattr(req, field) != value:
                setattr(req, field, value)
                changed.append(field)
    if budget_id is not UNCHANGED:
        budget = _resolve_budget(budget_id)
        if req.budget_id != (budget.pk if budget else None):
            req.budget = budget
            changed.append("budget")
            budget_line = budget.name[:100] if budget else ""
    for field, value in (
        ("category", category),
        ("description", description),
        ("justification", justification),
        ("amount_requested", amount),
        ("budget_line", budget_line),
        ("payee", payee.strip() if payee is not None else None),
    ):
        if value is not None and getattr(req, field) != value:
            setattr(req, field, value)
            changed.append(field)

    # Department is handled separately because it's a FK — comparing
    # ids, not instances, catches the "same department" case correctly.
    if department_id is not UNCHANGED:
        dept = _resolve_department(department_id)
        if req.department_id != (dept.pk if dept else None):
            req.department = dept
            changed.append("department")

    if not changed:
        # Nothing to do. Returning the unchanged instance is friendlier
        # than raising — the caller's intent is satisfied.
        return req

    req.updated_by = actor
    changed.extend(["updated_by", "updated_at"])
    req.save(update_fields=list(set(changed)))

    record_audit_log(
        actor=actor,
        action="requisition.draft_updated",
        entity="requisitions.Requisition",
        entity_id=req.pk,
        extra={"changed_fields": sorted(set(changed))},
    )
    return req


__all__ = ["create_requisition", "update_draft"]