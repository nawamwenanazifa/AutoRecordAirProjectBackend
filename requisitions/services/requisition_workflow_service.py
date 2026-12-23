"""
requisitions/services/requisition_workflow_service.py
=====================================================

The Requisition state machine (spec §1, §3, §5, §8, §9, §11).

This file is the authoritative implementation of the workflow. Every
transition of the 11-state lifecycle lives here. No view, no
serializer, no admin action, no management command changes a
Requisition's status without going through one of these functions —
if the workflow ever misbehaves, the bug is in this file.

The three hard rules the spec requires
---------------------------------------
1. No self-approval — requestor ≠ approver at every level (§5.A).
   Enforced by ``_assert_actor_not_requester`` in every approval
   method.

2. Only Director authorization allows payment (§1, §5.D). Enforced by
   ``execute_payment`` refusing unless the current status is
   AUTHORIZED.

3. Cannot skip levels — every transition has an explicit predecessor
   (§8). Enforced by ``_assert_status`` in every method.

Cross-module hooks
------------------
Two deferred hooks are provided so downstream modules can react to
workflow events without this file importing them:

    register_notification_hook(fn)
        Fired on every state change. The Notifications module installs
        a handler that sends in-system and email alerts (§7).

    register_finance_reservation_hook(fn)
        Fired only on AUTHORIZED. The Finance module installs a handler
        that reserves the amount in the ledger and marks the
        requisition as a Committed Expense (§9).

Both hooks are no-ops until their module registers a handler — which
is why the workflow runs correctly even with the Notifications and
Finance-reservation modules absent.
"""
from __future__ import annotations

import logging

from django.db import transaction
from django.utils import timezone

from core.exceptions import BusinessRuleViolation
from core.services.audit import record_audit_log
from requisitions.constants import FinanceRecommendation, RequisitionAction, RequisitionStatus
from requisitions.exceptions import (
    InvalidTransition,
    PaymentAlreadyRecorded,
    RequisitionAlreadyInStatus,
    RequisitionNotFound,
    RequisitionNotAuthorized,
    SelfApprovalForbidden,
)
from requisitions.models import Requisition, RequisitionStatusChange
from requisitions.services.requisition_threshold_service import check_extra_approval


# =============================================================================
# DEFERRED HOOKS — installed at AppConfig.ready() by their modules
# -----------------------------------------------------------------------------
# Rather than importing Notifications/Finance here (which would create
# a circular dependency at app-startup), those modules push a callable
# into these globals. Both hooks are wrapped in try/except when called
# — a failing hook must never roll back a successful workflow
# transition.
# =============================================================================

_logger = logging.getLogger("requisitions.workflow")

_notification_hook = None
_finance_reservation_hook = None


def register_notification_hook(fn):
    """Install the notification handler. Called by Notifications at ready().

    Expected signature::

        fn(*, requisition, previous_status, new_status, actor, extra)
    """
    global _notification_hook
    _notification_hook = fn


def register_finance_reservation_hook(fn):
    """Install the finance-reservation handler. Called by Finance at ready().

    Expected signature::

        fn(*, requisition, actor)
    """
    global _finance_reservation_hook
    _finance_reservation_hook = fn


_budget_checker = None
_payment_recorded_hook = None


def register_budget_checker(fn):
    """Install Finance's budget validation (§8). Called by Finance at ready().

    Expected signature: ``fn(*, requisition, actor)``; raises a
    BusinessRuleViolation when the amount does not fit the budget.
    Unlike the notification hook, its errors are NOT swallowed: an
    approval that fails the budget check must not happen.
    """
    global _budget_checker
    _budget_checker = fn


def register_payment_recorded_hook(fn):
    """Install Finance's expense-ledger writer (§9). Called at ready().

    Expected signature: ``fn(*, requisition, actor)``. Runs inside the
    payment transaction: if it fails, the payment is not recorded.
    """
    global _payment_recorded_hook
    _payment_recorded_hook = fn


def _check_budget(*, requisition, actor):
    if _budget_checker is not None:
        _budget_checker(requisition=requisition, actor=actor)


def _notify(*, requisition, previous_status, new_status, actor, extra=None):
    """Fire the notification hook if one is registered. Never raises."""
    if _notification_hook is None:
        return
    try:
        # Savepoint: a failing notification must not poison the
        # surrounding transaction (the transition itself still commits).
        with transaction.atomic():
            _notification_hook(
                requisition=requisition,
                previous_status=previous_status,
                new_status=new_status,
                actor=actor,
                extra=extra or {},
            )
    except Exception:  # noqa: BLE001
        # A failed notification must not roll back the workflow. Log
        # and continue — the state change already succeeded and the
        # audit trail already captured it.
        _logger.exception(
            "Notification hook failed for requisition %s", requisition.pk,
        )


def _reserve_in_finance(*, requisition, actor):
    """Fire the finance-reservation hook if one is registered."""
    if _finance_reservation_hook is None:
        return
    try:
        _finance_reservation_hook(requisition=requisition, actor=actor)
    except Exception:  # noqa: BLE001
        _logger.exception(
            "Finance reservation hook failed for requisition %s", requisition.pk,
        )


# =============================================================================
# INTERNAL HELPERS — used by every transition below
# =============================================================================

def _get_requisition(requisition_id):
    """Fetch and row-lock a live requisition, or raise RequisitionNotFound.

    Every transition runs inside ``transaction.atomic`` and locks the
    row first, so two approvers (or a double click) cannot apply the
    same step twice or interleave half-written history.
    """
    req = Requisition.objects.select_for_update().filter(pk=requisition_id).first()
    if req is None:
        raise RequisitionNotFound()
    return req


def _assert_actor_not_requester(requisition, actor):
    """§5.A — the requestor cannot be the approver at any level.

    Applied to every approval method: Finance review, Station Manager,
    Director, Accountant. A requisition created by the Director still
    cannot be authorized by the Director."""
    if requisition.requester_id == actor.pk:
        raise SelfApprovalForbidden()


def _assert_status(requisition, expected):
    """Refuse unless the requisition is in the exact expected state.

    This is the "cannot skip levels" rule (§8). Every transition calls
    this before doing anything else, which means a request to advance
    a requisition from any state other than its designated predecessor
    fails before any side effects run."""
    allowed = expected if isinstance(expected, (set, frozenset, tuple, list)) else {expected}
    if requisition.status not in allowed:
        expected_text = "' or '".join(sorted(str(a) for a in allowed))
        raise InvalidTransition(
            message=(
                f"Expected status '{expected_text}', found "
                f"'{requisition.status}'."
            ),
        )


def _transition(*, requisition, actor, new_status, action, reason="", extra=None):
    """Apply one status change. THE only place status changes.

    Doing all five things here (row update, status-change history,
    audit log, notification hook, idempotency check) in one function
    means every transition behaves identically. Adding a new transition
    is: define the method, call ``_transition``. Nothing else changes.

    Order matters — the row update, history row, and audit log all
    happen inside the caller's transaction, so a failure mid-way rolls
    everything back. The notification hook fires last, outside the
    atomic block's critical section, and cannot break the transition.
    """
    previous = requisition.status

    # Idempotency guard — attempting to set the same status twice is a
    # conflict, not a no-op. This catches bugs where a client retries
    # an action the workflow already advanced.
    if previous == new_status:
        raise RequisitionAlreadyInStatus()

    requisition.status = new_status
    requisition.updated_by = actor
    requisition.save(update_fields=["status", "updated_by", "updated_at"])

    # Immutable history — one row per transition, never edited. §11.
    RequisitionStatusChange.objects.create(
        requisition=requisition,
        previous_status=previous,
        new_status=new_status,
        changed_by=actor,
        reason=reason or "",
        created_by=actor,
        updated_by=actor,
    )

    record_audit_log(
        actor=actor,
        action=action,
        entity="requisitions.Requisition",
        entity_id=requisition.pk,
        extra={
            "previous_status": previous,
            "new_status": new_status,
            **(extra or {}),
        },
    )

    _notify(
        requisition=requisition,
        previous_status=previous,
        new_status=new_status,
        actor=actor,
        extra=extra,
    )
    return requisition


# =============================================================================
# TRANSITIONS — Requestor
# -----------------------------------------------------------------------------
# The only transition the requester themselves can trigger. Everything
# after this point is an approval or a payment execution.
# =============================================================================

@transaction.atomic
def submit_requisition(*, requisition_id, actor):
    """DRAFT → SUBMITTED (§3 step 1).

    Only the requester may submit their own requisition. Not even HR
    Officer or Admin can submit on their behalf — the submit act is
    the requester's own attestation that the request is real.

    Raises:
        RequisitionNotFound
        InvalidTransition      — status is not DRAFT
        SelfApprovalForbidden  — actor is not the requester
    """
    req = _get_requisition(requisition_id)
    _assert_status(req, RequisitionStatus.DRAFT)

    # The actor must be the requester — no proxy submission.
    if req.requester_id != actor.pk:
        raise SelfApprovalForbidden(
            message="Only the requester may submit their own requisition.",
        )

    req.submitted_at = timezone.now()
    req.save(update_fields=["submitted_at", "updated_at"])

    return _transition(
        requisition=req,
        actor=actor,
        new_status=RequisitionStatus.SUBMITTED,
        action=RequisitionAction.SUBMITTED,
    )


# =============================================================================
# TRANSITIONS — Finance
# -----------------------------------------------------------------------------
# Finance has three transitions in the standard flow: receive, forward
# to Station Manager, and forward to Director. Each one is a separate
# step so the audit trail shows exactly when Finance touched the
# requisition, and the timeline view can render each handoff.
# =============================================================================

@transaction.atomic
def finance_receive(*, requisition_id, actor):
    """SUBMITTED → UNDER_FINANCE_REVIEW (§3 step 2).

    The finance reviewer must not be the requester. This is enforced
    even though in practice a requester rarely holds a finance role —
    when one does, the rule still applies.
    """
    req = _get_requisition(requisition_id)
    _assert_status(req, RequisitionStatus.SUBMITTED)
    _assert_actor_not_requester(req, actor)

    # Record who is reviewing, so the requisition detail view can show
    # "currently with: <name>" and the timeline can attribute the
    # review.
    req.finance_reviewer = actor
    req.finance_reviewed_at = timezone.now()
    req.save(update_fields=[
        "finance_reviewer", "finance_reviewed_at", "updated_at",
    ])

    return _transition(
        requisition=req,
        actor=actor,
        new_status=RequisitionStatus.UNDER_FINANCE_REVIEW,
        action=RequisitionAction.FINANCE_RECEIVED,
    )


@transaction.atomic
def finance_forward_to_station_manager(*, requisition_id, actor, comment="", recommendation=""):
    """UNDER_FINANCE_REVIEW → SENT_TO_STATION_MANAGER (§3 step 3).

    The comment parameter becomes the "Finance Comment" the spec
    mentions in §4 (Review Fields). It's stored in the status-change
    history row, so the timeline reads as a conversation. The
    recommendation (§5 "recommend approval or rejection") is advice: the
    Station Manager still decides.
    """
    req = _get_requisition(requisition_id)
    # Also from DECLINED_BY_STATION_MANAGER: a declined requisition is
    # returned to Finance, who may send it up again with a new comment.
    _assert_status(req, {
        RequisitionStatus.UNDER_FINANCE_REVIEW,
        RequisitionStatus.DECLINED_BY_STATION_MANAGER,
    })
    _assert_actor_not_requester(req, actor)
    if recommendation == FinanceRecommendation.REJECT and not comment.strip():
        raise BusinessRuleViolation(
            message="Say why you recommend rejecting it.", code="REQUISITION_REASON_REQUIRED",
        )
    if recommendation:
        req.finance_recommendation = recommendation
        req.save(update_fields=["finance_recommendation", "updated_at"])
        label = FinanceRecommendation(recommendation).label
        comment = f"{label}: {comment}" if comment.strip() else f"{label}."

    return _transition(
        requisition=req,
        actor=actor,
        new_status=RequisitionStatus.SENT_TO_STATION_MANAGER,
        action=RequisitionAction.FINANCE_FORWARDED,
        reason=comment,
        extra={"recommendation": recommendation} if recommendation else None,
    )


@transaction.atomic
def finance_return(*, requisition_id, actor, reason):
    """Back to DRAFT, for the requester to correct and submit again.

    From UNDER_FINANCE_REVIEW, or from a declined state, which is also
    with Finance. The whole chain starts over when it is submitted again,
    so what the earlier reviewers decided no longer stands.
    """
    if not (reason or "").strip():
        raise BusinessRuleViolation(
            message="Say what the requester has to correct.", code="REQUISITION_REASON_REQUIRED",
        )
    req = _get_requisition(requisition_id)
    _assert_status(req, {
        RequisitionStatus.UNDER_FINANCE_REVIEW,
        RequisitionStatus.DECLINED_BY_STATION_MANAGER,
        RequisitionStatus.DECLINED_BY_DIRECTOR,
    })
    _assert_actor_not_requester(req, actor)

    cleared = (
        "submitted_at", "finance_reviewer", "finance_reviewed_at", "station_manager", "sm_decided_at",
        "extra_approver", "extra_approved_at", "director", "director_decided_at",
    )
    for field in cleared:
        setattr(req, field, None)
    req.finance_recommendation = ""
    req.save(update_fields=[*cleared, "finance_recommendation", "updated_at"])

    return _transition(
        requisition=req,
        actor=actor,
        new_status=RequisitionStatus.DRAFT,
        action=RequisitionAction.FINANCE_RETURNED,
        reason=reason.strip(),
        extra={"reason": reason.strip()},
    )


# =============================================================================
# TRANSITIONS — Station Manager
# -----------------------------------------------------------------------------
# Two possible outcomes: approve (workflow continues) or decline
# (workflow terminates). Both set station_manager and sm_decided_at on
# the requisition so the detail view shows who decided.
# =============================================================================

@transaction.atomic
def station_manager_approve(*, requisition_id, actor, comment=""):
    """SENT_TO_STATION_MANAGER → APPROVED_BY_STATION_MANAGER (§3 step 4)."""
    req = _get_requisition(requisition_id)
    _assert_status(req, RequisitionStatus.SENT_TO_STATION_MANAGER)
    _assert_actor_not_requester(req, actor)
    _check_budget(requisition=req, actor=actor)

    req.station_manager = actor
    req.sm_decided_at = timezone.now()
    req.save(update_fields=[
        "station_manager", "sm_decided_at", "updated_at",
    ])

    return _transition(
        requisition=req,
        actor=actor,
        new_status=RequisitionStatus.APPROVED_BY_STATION_MANAGER,
        action=RequisitionAction.STATION_MANAGER_APPROVED,
        reason=comment,
    )


@transaction.atomic
def station_manager_decline(*, requisition_id, actor, reason):
    """SENT_TO_STATION_MANAGER → DECLINED_BY_STATION_MANAGER (§3 step 4).

    The requisition is returned to Finance (spec §3), which may forward
    it to the Station Manager again or close it.
    """
    # A decline is a substantive decision; a reason is mandatory so
    # the requestor knows what to change next time.
    if not reason or not reason.strip():
        raise BusinessRuleViolation(
            message="A decline reason is required.",
            code="REQUISITION_DECLINE_REASON_REQUIRED",
        )

    req = _get_requisition(requisition_id)
    _assert_status(req, RequisitionStatus.SENT_TO_STATION_MANAGER)
    _assert_actor_not_requester(req, actor)

    req.station_manager = actor
    req.sm_decided_at = timezone.now()
    req.save(update_fields=[
        "station_manager", "sm_decided_at", "updated_at",
    ])

    return _transition(
        requisition=req,
        actor=actor,
        new_status=RequisitionStatus.DECLINED_BY_STATION_MANAGER,
        action=RequisitionAction.STATION_MANAGER_DECLINED,
        reason=reason.strip(),
    )


# =============================================================================
# TRANSITIONS — Finance (second pass)
# -----------------------------------------------------------------------------
# After the Station Manager approves, Finance does a second forward —
# this time to the Director. It's a separate step (not combined with
# the SM approval) because the workflow explicitly shows Finance
# touching the requisition twice, matching the spec's "Sends back to
# Finance ... Finance reviews again" language.
# =============================================================================

@transaction.atomic
def finance_send_to_director(*, requisition_id, actor, comment=""):
    """APPROVED_BY_STATION_MANAGER → SENT_TO_DIRECTOR (§3 step 4 continued)."""
    req = _get_requisition(requisition_id)
    # Also from DECLINED_BY_DIRECTOR (returned to Finance, spec §3).
    _assert_status(req, {
        RequisitionStatus.APPROVED_BY_STATION_MANAGER,
        RequisitionStatus.DECLINED_BY_DIRECTOR,
    })
    _assert_actor_not_requester(req, actor)

    return _transition(
        requisition=req,
        actor=actor,
        new_status=RequisitionStatus.SENT_TO_DIRECTOR,
        action=RequisitionAction.FINANCE_FORWARDED,
        reason=comment,
    )


# =============================================================================
# TRANSITIONS — Director
# -----------------------------------------------------------------------------
# The Director's authorization is the gate. Without it, no payment can
# be executed. This is the spec's most consequential rule (§1).
# =============================================================================

@transaction.atomic
def director_authorize(*, requisition_id, actor, comment=""):
    """SENT_TO_DIRECTOR → AUTHORIZED (§3 step 5).

    This transition unlocks payment. It fires the finance-reservation
    hook (§9), which is where the amount becomes a Committed Expense
    in the ledger. If the hook is unregistered, the workflow still
    completes — the requisition is AUTHORIZED regardless.
    """
    req = _get_requisition(requisition_id)
    _assert_status(req, RequisitionStatus.SENT_TO_DIRECTOR)
    _assert_actor_not_requester(req, actor)
    check_extra_approval(req, director=actor)
    _check_budget(requisition=req, actor=actor)

    req.director = actor
    req.director_decided_at = timezone.now()
    req.save(update_fields=[
        "director", "director_decided_at", "updated_at",
    ])

    req = _transition(
        requisition=req,
        actor=actor,
        new_status=RequisitionStatus.AUTHORIZED,
        action=RequisitionAction.DIRECTOR_AUTHORIZED,
        reason=comment,
    )

    # §9 — "When requisition is Authorized: Automatically reserved in
    # financial ledger, Marked as Committed Expense."
    _reserve_in_finance(requisition=req, actor=actor)

    return req


@transaction.atomic
def director_decline(*, requisition_id, actor, reason):
    """SENT_TO_DIRECTOR → DECLINED_BY_DIRECTOR (§3 step 5).

    Returned to Finance (spec §3), which may send it to the Director
    again or close it. Until then payment cannot be executed.
    """
    if not reason or not reason.strip():
        raise BusinessRuleViolation(
            message="A decline reason is required.",
            code="REQUISITION_DECLINE_REASON_REQUIRED",
        )

    req = _get_requisition(requisition_id)
    _assert_status(req, RequisitionStatus.SENT_TO_DIRECTOR)
    _assert_actor_not_requester(req, actor)

    req.director = actor
    req.director_decided_at = timezone.now()
    req.save(update_fields=[
        "director", "director_decided_at", "updated_at",
    ])

    return _transition(
        requisition=req,
        actor=actor,
        new_status=RequisitionStatus.DECLINED_BY_DIRECTOR,
        action=RequisitionAction.DIRECTOR_DECLINED,
        reason=reason.strip(),
    )


# =============================================================================
# TRANSITIONS — Accountant
# -----------------------------------------------------------------------------
# The only money-movement transition. Cannot run unless the Director
# has already authorized. This is where §1's rule "no payment is
# effected without structured multi-level approval" becomes enforced
# code.
# =============================================================================

@transaction.atomic
def execute_payment(*, requisition_id, actor, payment_reference, payment_method=""):
    """AUTHORIZED → PAYMENT_PROCESSED (§3 step 6).

    Raises:
        RequisitionNotFound
        PaymentAlreadyRecorded  — status is already PAYMENT_PROCESSED
        RequisitionNotAuthorized — status is anything else
        SelfApprovalForbidden    — actor is the requester
    """
    req = _get_requisition(requisition_id)

    # Two distinct refusals, each with its own code, so the API can
    # tell "you already paid this" apart from "you're trying to pay
    # something that was never authorized".
    if req.status != RequisitionStatus.AUTHORIZED:
        if req.status == RequisitionStatus.PAYMENT_PROCESSED:
            raise PaymentAlreadyRecorded()
        raise RequisitionNotAuthorized()

    _assert_actor_not_requester(req, actor)
    if not (payment_reference or "").strip():
        raise BusinessRuleViolation(
            message="A payment reference (cheque, transfer or receipt number) is required.",
            code="REQUISITION_PAYMENT_REFERENCE_REQUIRED",
        )

    req.payment_executed_by = actor
    req.payment_processed_at = timezone.now()
    req.payment_reference = payment_reference or ""
    req.payment_method = payment_method
    req.save(update_fields=[
        "payment_executed_by", "payment_processed_at",
        "payment_reference", "payment_method", "updated_at",
    ])

    req = _transition(
        requisition=req,
        actor=actor,
        new_status=RequisitionStatus.PAYMENT_PROCESSED,
        action=RequisitionAction.PAYMENT_EXECUTED,
        extra={"payment_reference": payment_reference},
    )
    if _payment_recorded_hook is not None:
        _payment_recorded_hook(requisition=req, actor=actor)
    return req


# =============================================================================
# TRANSITIONS — Finance (close)
# -----------------------------------------------------------------------------
# The workflow's final act. Closing marks the requisition as no longer
# needing attention; it stays in the DB forever for reporting.
# =============================================================================

@transaction.atomic
def close_requisition(*, requisition_id, actor, comment=""):
    """PAYMENT_PROCESSED → CLOSED (§3 step 6 final).

    Any actor with finance review permission may close — deliberately
    not restricted to the original reviewer, so an absent Finance
    Officer doesn't block closure.
    """
    req = _get_requisition(requisition_id)
    # Finance also closes a requisition that was declined and will not
    # go forward again.
    _assert_status(req, {
        RequisitionStatus.PAYMENT_PROCESSED,
        RequisitionStatus.DECLINED_BY_STATION_MANAGER,
        RequisitionStatus.DECLINED_BY_DIRECTOR,
    })

    req.closed_at = timezone.now()
    req.save(update_fields=["closed_at", "updated_at"])

    return _transition(
        requisition=req,
        actor=actor,
        new_status=RequisitionStatus.CLOSED,
        action=RequisitionAction.CLOSED,
        reason=comment,
    )


__all__ = [
    "close_requisition",
    "director_authorize",
    "director_decline",
    "execute_payment",
    "finance_forward_to_station_manager",
    "finance_receive",
    "finance_return",
    "finance_send_to_director",
    "register_budget_checker",
    "register_finance_reservation_hook",
    "register_notification_hook",
    "register_payment_recorded_hook",
    "station_manager_approve",
    "station_manager_decline",
    "submit_requisition",
]