"""
hr/services/salary_service.py
=============================

Write operations for SalaryStructure.

Salary data is classified. The view layer is responsible for gating
these services behind HRPermission.MANAGE_SALARY. The services
themselves are agnostic to the caller's role — they enforce only
business rules, not access rules.

Business rules enforced here
----------------------------
- Creating a new structure automatically supersedes the current one
  (sets ``is_active=False`` on it). History is preserved; nothing is
  deleted. This is the standard pattern for a pay-record change.
- Amounts must be non-negative. The DB constraints catch this too,
  but we validate earlier so the API returns a clear field error
  instead of an IntegrityError.
- A superseded structure is immutable. Corrections are made by
  creating a new structure, not by editing history.
- Every state change writes an audit row (§6, §11).

Conventions (matching every other service in the project)
---------------------------------------------------------
- Every public function runs inside ``transaction.atomic``.
- Every public function takes an explicit ``actor``.
- Rule violations raise a subclass of ``core.exceptions.BaseAppException``.
- ``record_audit_log`` is called after every state change, inside the
  transaction, so a failed audit write rolls back the change too.
"""
from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.utils import timezone

from core.exceptions import BusinessRuleViolation
from core.services.audit import record_audit_log
from hr.exceptions import SalaryStructureNotFound
from hr.models import SalaryStructure


# =============================================================================
# INTERNAL HELPERS
# =============================================================================

def _deactivate_current(user, actor):
    """Mark the user's current active structure as superseded.

    Returns the superseded structure, or None if the user had no
    active structure. Called before creating a new one so the
    partial unique constraint (one active per user) is never violated.
    """
    current = SalaryStructure.objects.current_for_user(user.pk)
    if current is None:
        return None
    current.is_active = False
    current.updated_by = actor
    current.save(update_fields=["is_active", "updated_by", "updated_at"])
    return current


# =============================================================================
# PUBLIC OPERATIONS
# =============================================================================

@transaction.atomic
def create_structure(
    *,
    user,
    gross_monthly,
    actor,
    currency=None,
    housing_allowance=0,
    transport_allowance=0,
    other_allowances=0,
    effective_from=None,
    notes="",
):
    """Create a new salary structure and supersede the existing one.

    Parameters
    ----------
    user : accounts.User
        The staff member whose pay terms are being set.
    gross_monthly : Decimal
        Monthly gross pay. Must be >= 0.
    actor : accounts.User
        The user performing the action. Recorded in the audit trail.
    currency : str, optional
        ISO-4217 code. Defaults to the model's default (station currency).
    housing_allowance, transport_allowance, other_allowances : Decimal
        Monthly additions. Must be >= 0.
    effective_from : date, optional
        The date these terms take effect. Defaults to today.
    notes : str
        Internal HR notes. Not for payroll output.

    Returns
    -------
    SalaryStructure
        The newly created structure.

    Raises
    ------
    django.core.exceptions.ValidationError
        If any amount is negative. The DB constraint catches this too,
        but validating here produces a field-scoped error the API can
        render cleanly.
    """
    # --- Validate before touching the DB -----------------------------------
    for label, amount in (
        ("gross_monthly", gross_monthly),
        ("housing_allowance", housing_allowance),
        ("transport_allowance", transport_allowance),
        ("other_allowances", other_allowances),
    ):
        if amount is not None and amount < 0:
            raise DjangoValidationError(
                {label: "Amount must be zero or positive."}
            )

    # --- Supersede the current structure (if any) --------------------------
    previous = _deactivate_current(user, actor)

    # --- Create the new one ------------------------------------------------
    kwargs = dict(
        user=user,
        gross_monthly=gross_monthly,
        housing_allowance=housing_allowance,
        transport_allowance=transport_allowance,
        other_allowances=other_allowances,
        effective_from=effective_from or timezone.localdate(),
        notes=notes,
        is_active=True,
        created_by=actor,
        updated_by=actor,
    )
    if currency:
        kwargs["currency"] = currency

    structure = SalaryStructure.objects.create(**kwargs)

    # --- Audit -------------------------------------------------------------
    record_audit_log(
        actor=actor,
        action="salary.structure.created",
        entity="hr.SalaryStructure",
        entity_id=structure.pk,
        extra={
            "user_id": str(user.pk),
            "gross_monthly": str(gross_monthly),
            "currency": structure.currency,
            "superseded_id": str(previous.pk) if previous else None,
        },
    )
    return structure


@transaction.atomic
def update_active_structure(
    *,
    structure_id,
    actor,
    gross_monthly=None,
    housing_allowance=None,
    transport_allowance=None,
    other_allowances=None,
    notes=None,
):
    """Update the fields of an ACTIVE salary structure.

    Superseded structures cannot be edited. A historical pay record is
    immutable for audit reasons — to change the terms of a superseded
    structure, create a new one (the service will supersede the current
    active row and preserve history automatically).

    Parameters
    ----------
    structure_id : UUID
        Primary key of the structure to update.
    actor : accounts.User
        The user performing the action.
    gross_monthly, housing_allowance, transport_allowance,
    other_allowances : Decimal, optional
        New values. Only supplied fields are changed.
    notes : str, optional
        New notes. Only supplied if not None.

    Returns
    -------
    SalaryStructure
        The updated structure. If no fields changed, the same instance
        is returned unchanged (and no audit row is written).

    Raises
    ------
    SalaryStructureNotFound
        No live structure with the given id.
    BusinessRuleViolation
        The structure exists but is not active (superseded).
    """
    structure = SalaryStructure.objects.filter(pk=structure_id).first()
    if structure is None:
        raise SalaryStructureNotFound()

    if not structure.is_active:
        raise BusinessRuleViolation(
            message="Superseded salary structures cannot be edited. Create a new one.",
            code="HR_SALARY_SUPERSEDED",
        )

    # --- Apply changes ------------------------------------------------------
    changed = []
    for field, value in (
        ("gross_monthly", gross_monthly),
        ("housing_allowance", housing_allowance),
        ("transport_allowance", transport_allowance),
        ("other_allowances", other_allowances),
        ("notes", notes),
    ):
        if value is not None and getattr(structure, field) != value:
            setattr(structure, field, value)
            changed.append(field)

    if not changed:
        return structure

    structure.updated_by = actor
    changed.extend(["updated_by", "updated_at"])
    structure.save(update_fields=list(set(changed)))

    # --- Audit -------------------------------------------------------------
    record_audit_log(
        actor=actor,
        action="salary.structure.updated",
        entity="hr.SalaryStructure",
        entity_id=structure.pk,
        extra={"changed_fields": sorted(set(changed))},
    )
    return structure


__all__ = ["create_structure", "update_active_structure"]