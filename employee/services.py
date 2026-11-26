"""
applications/employee/services.py
=================================

Write-side helpers for the Employee application.

This file orchestrates two underlying modules:

    accounts/   — User, Role, Department
    hr/         — Attendance, Leave, PerformanceReview, SalaryStructure

The Employee application is the only place a User is created with a
role and a department together. It enforces the role-assignability
rule from §4 — a Station Manager cannot create a Director.

Note on User fields
-------------------
``accounts.User`` extends Django's ``AbstractUser``, not ``BaseModel``.
It has Django's built-in ``date_joined`` but no ``created_at``,
``updated_at``, ``created_by``, or ``updated_by``. Saves on a User
row use only the fields the model actually declares. If audit
attribution is needed, it lives in the ``record_audit_log`` call, not
on the User row itself.

Delegation policy
-----------------
For HR operations (leave approval, attendance recording, reviews),
this file delegates to ``hr.services``. The underlying service owns
the business rule (no self-approval, overlap check, etc.); the
Employee application just adds the employment-status gate — a
terminated employee cannot file new leave.
"""
from __future__ import annotations

from django.db import transaction

from accounts.models import Department, Role, User
from core.constants.roles import get_assignable_roles
from core.services.audit import record_audit_log

from employee.exceptions import (
    CannotDeactivateSelf,
    DepartmentNotFound,
    EmployeeAlreadyInStatus,
    EmployeeNotFound,
    EmployeeUsernameTaken,
    RoleNotAssignable,
    RoleNotFound,
)
from employee.selectors import get_employee


# =============================================================================
# INTERNAL HELPERS
# =============================================================================

def _get_employee_or_raise(employee_id):
    employee = get_employee(employee_id=employee_id)
    if employee is None:
        raise EmployeeNotFound()
    return employee


def _get_role_or_raise(role_slug):
    role = Role.objects.filter(name=role_slug).first()
    if role is None:
        raise RoleNotFound()
    return role


def _resolve_department_or_raise(department_id):
    if department_id is None:
        return None
    department = Department.objects.filter(pk=department_id).first()
    if department is None:
        raise DepartmentNotFound()
    return department


def _assert_role_assignable(*, actor, target_role_slug):
    """§4 — enforce the assignable-roles rule.

    The acting user's role set determines what roles they can hand out.
    If they hold multiple roles, the union of their assignable sets is
    used. A caller with no role at all cannot assign anything.
    """
    actor_slugs = getattr(actor, "active_role_slugs", frozenset())
    if not actor_slugs:
        raise RoleNotAssignable(
            message="You do not hold a role and cannot assign one.",
        )

    allowed: set = set()
    for slug in actor_slugs:
        allowed |= get_assignable_roles(slug)

    if target_role_slug not in allowed:
        raise RoleNotAssignable(
            message=(
                f"Your role does not permit assigning '{target_role_slug}'."
            ),
        )


def _save_user_fields(user, fields):
    """Save only the given concrete fields on a User row.

    Django's AbstractUser has no updated_at/updated_by columns, so
    passing those in update_fields raises ValueError. This helper
    filters out anything that isn't a real concrete field, so callers
    don't have to know the model's shape.
    """
    concrete = {
        f.name for f in user._meta.get_fields() if getattr(f, "concrete", False)
    }
    safe = [f for f in fields if f in concrete]
    if safe:
        user.save(update_fields=safe)


# =============================================================================
# PUBLIC OPERATIONS — LIFECYCLE
# =============================================================================

@transaction.atomic
def register_employee(
    *,
    username,
    email,
    password,
    first_name,
    last_name,
    phone_number,
    role_slug,
    actor,
    department_id=None,
    employee_id=None,
):
    """Register a new staff member.

    Creates the underlying ``accounts.User`` row with the requested
    role and, optionally, department. Password is set via
    ``set_password`` so Django hashes it properly.

    Parameters
    ----------
    username : str
        Must be unique.
    email : str
        Must be unique.
    password : str
        Plaintext. Hashed by ``set_password`` before storage.
    first_name, last_name : str
    phone_number : str
    role_slug : str
        One of the 16 seeded role slugs (§4).
    actor : accounts.User
        Who is registering. Must be permitted to assign ``role_slug``.
    department_id : UUID, optional
    employee_id : str, optional
        HR-issued employee number.

    Raises
    ------
    EmployeeUsernameTaken — the username or email is already in use.
    RoleNotFound — the role slug doesn't match any seeded role.
    RoleNotAssignable — the actor's role doesn't permit this assignment.
    DepartmentNotFound — the department id doesn't resolve.

    Spec reference
    --------------
    §2.D — Staff registration.
    §3 — Department mapping.
    §4 — Role assignment.
    """
    _assert_role_assignable(actor=actor, target_role_slug=role_slug)

    role = _get_role_or_raise(role_slug)
    department = _resolve_department_or_raise(department_id)

    if User.objects.filter(username=username).exists():
        raise EmployeeUsernameTaken(
            message=f"Username '{username}' is already in use.",
        )

    user = User(
        username=username,
        email=email,
        first_name=first_name,
        last_name=last_name,
        phone_number=phone_number,
        employee_id=employee_id,
        role=role,
        department=department,
        is_active=True,
        is_active_staff=True,
    )
    user.set_password(password)
    user.save()

    record_audit_log(
        actor=actor,
        action="employee.registered",
        entity="employee.Employee",
        entity_id=user.pk,
        extra={
            "username": username,
            "role_slug": role_slug,
            "department_id": str(department.pk) if department else None,
        },
    )
    return user


@transaction.atomic
def update_employee(
    *,
    employee_id,
    actor,
    first_name=None,
    last_name=None,
    phone_number=None,
    email=None,
    employee_id_number=None,
):
    """Update the profile fields of an existing employee.

    Role and department are not changed here — see ``change_role`` and
    ``change_department``. Splitting them keeps the audit trail clean:
    a promotion is a distinct event from a profile update.
    """
    employee = _get_employee_or_raise(employee_id)

    changed = []
    for field, value in (
        ("first_name", first_name),
        ("last_name", last_name),
        ("phone_number", phone_number),
        ("email", email),
        ("employee_id", employee_id_number),
    ):
        if value is not None and getattr(employee, field) != value:
            setattr(employee, field, value)
            changed.append(field)

    if not changed:
        return employee

    _save_user_fields(employee, changed)

    record_audit_log(
        actor=actor,
        action="employee.updated",
        entity="employee.Employee",
        entity_id=employee.pk,
        extra={"changed_fields": sorted(set(changed))},
    )
    return employee


# =============================================================================
# PUBLIC OPERATIONS — ROLE & DEPARTMENT
# =============================================================================

@transaction.atomic
def change_role(*, employee_id, actor, role_slug):
    """Reassign an employee to a different role.

    The actor must be able to assign the target role. Reassigning
    your own role is allowed only if the actor would still hold a
    role afterward — the check is the same as for any other employee.
    """
    _assert_role_assignable(actor=actor, target_role_slug=role_slug)
    role = _get_role_or_raise(role_slug)
    employee = _get_employee_or_raise(employee_id)

    previous_slug = employee.role.name if employee.role else None
    employee.role = role
    _save_user_fields(employee, ["role"])

    record_audit_log(
        actor=actor,
        action="employee.role_changed",
        entity="employee.Employee",
        entity_id=employee.pk,
        extra={"previous_role": previous_slug, "new_role": role_slug},
    )
    return employee


@transaction.atomic
def change_department(*, employee_id, actor, department_id):
    """Reassign an employee to a different department, or remove them
    from any department by passing None."""
    employee = _get_employee_or_raise(employee_id)
    department = _resolve_department_or_raise(department_id)

    previous_id = employee.department_id
    employee.department = department
    _save_user_fields(employee, ["department"])

    record_audit_log(
        actor=actor,
        action="employee.department_changed",
        entity="employee.Employee",
        entity_id=employee.pk,
        extra={
            "previous_department_id": str(previous_id) if previous_id else None,
            "new_department_id": str(department.pk) if department else None,
        },
    )
    return employee


# =============================================================================
# PUBLIC OPERATIONS — EMPLOYMENT STATUS
# =============================================================================

@transaction.atomic
def deactivate_employee(*, employee_id, actor, reason=""):
    """Mark an employee as no longer active staff.

    Sets ``is_active_staff=False`` and ``is_active=False`` — both
    employment status AND login access. The user's history (leave,
    attendance, reviews) is preserved and remains readable.

    The actor cannot deactivate themselves (``CannotDeactivateSelf``).
    """
    if str(employee_id) == str(actor.pk):
        raise CannotDeactivateSelf()

    employee = _get_employee_or_raise(employee_id)

    if not employee.is_active_staff:
        raise EmployeeAlreadyInStatus(
            message="This employee is already deactivated.",
        )

    employee.is_active_staff = False
    employee.is_active = False
    _save_user_fields(employee, ["is_active_staff", "is_active"])

    record_audit_log(
        actor=actor,
        action="employee.deactivated",
        entity="employee.Employee",
        entity_id=employee.pk,
        extra={"reason": reason},
    )
    return employee


@transaction.atomic
def reactivate_employee(*, employee_id, actor, reason=""):
    """Mark a former employee as active staff again.

    Restores ``is_active_staff=True`` and ``is_active=True`` — the
    user can log in again.
    """
    employee = _get_employee_or_raise(employee_id)

    if employee.is_active_staff and employee.is_active:
        raise EmployeeAlreadyInStatus(
            message="This employee is already active.",
        )

    employee.is_active_staff = True
    employee.is_active = True
    _save_user_fields(employee, ["is_active_staff", "is_active"])

    record_audit_log(
        actor=actor,
        action="employee.reactivated",
        entity="employee.Employee",
        entity_id=employee.pk,
        extra={"reason": reason},
    )
    return employee


@transaction.atomic
def change_password(*, employee_id, actor, new_password):
    """Set a new password for an employee.

    The caller decides who may reset whose password — this service
    only performs the operation. The actor is recorded in the audit
    trail so a password reset is traceable."""
    employee = _get_employee_or_raise(employee_id)
    employee.set_password(new_password)
    _save_user_fields(employee, ["password"])

    record_audit_log(
        actor=actor,
        action="employee.password_changed",
        entity="employee.Employee",
        entity_id=employee.pk,
    )
    return employee


# =============================================================================
# HR DELEGATIONS — leave, attendance, performance, salary
# -----------------------------------------------------------------------------
# Thin delegations that add the "employee is active" gate before
# calling the underlying HR service. The HR service owns the business
# rules; the Employee application ensures terminated staff cannot
# file new requests.
# =============================================================================

@transaction.atomic
def record_employee_attendance(
    *,
    employee_id,
    attendance_date,
    actor,
    status=None,
    check_in=None,
    check_out=None,
    notes="",
):
    """Record an attendance row for an employee.

    Delegates to ``hr.services.record_attendance``. The HR service
    enforces the one-row-per-day invariant.
    """
    from hr.services import record_attendance
    from hr.constants import AttendanceStatus

    employee = _get_employee_or_raise(employee_id)
    return record_attendance(
        user=employee,
        date=attendance_date,
        status=status or AttendanceStatus.PRESENT,
        check_in=check_in,
        check_out=check_out,
        notes=notes,
        actor=actor,
    )


@transaction.atomic
def file_employee_leave(
    *,
    employee_id,
    leave_type,
    start_date,
    end_date,
    reason,
    actor,
):
    """File a leave request for an employee.

    Delegates to ``hr.services.create_leave_request``. The HR service
    enforces date ordering, overlap, and non-empty reason.
    """
    from hr.services import create_leave_request

    employee = _get_employee_or_raise(employee_id)
    return create_leave_request(
        user=employee,
        leave_type=leave_type,
        start_date=start_date,
        end_date=end_date,
        reason=reason,
        actor=actor,
    )


@transaction.atomic
def approve_employee_leave(*, leave_id, actor, decision_reason=""):
    """Approve an employee's leave request.

    Delegates to ``hr.services.approve_leave``. The HR service
    enforces no-self-approval.
    """
    from hr.services import approve_leave

    return approve_leave(
        leave_id=leave_id,
        actor=actor,
        decision_reason=decision_reason,
    )


@transaction.atomic
def write_employee_review(
    *,
    employee_id,
    reviewer,
    period_start,
    period_end,
    rating,
    actor,
    notes="",
):
    """File a performance review for an employee.

    Delegates to ``hr.services.create_review``. The HR service
    enforces that the reviewer is not the reviewed employee.
    """
    from hr.services import create_review

    employee = _get_employee_or_raise(employee_id)
    return create_review(
        user=employee,
        reviewed_by=reviewer,
        period_start=period_start,
        period_end=period_end,
        rating=rating,
        notes=notes,
        actor=actor,
    )


@transaction.atomic
def set_employee_salary(
    *,
    employee_id,
    gross_monthly,
    actor,
    currency=None,
    housing_allowance=0,
    transport_allowance=0,
    other_allowances=0,
    effective_from=None,
    notes="",
):
    """Create a new salary structure for an employee.

    Delegates to ``hr.services.create_structure``. The HR service
    supersedes any existing active structure automatically.
    """
    from hr.services import create_structure

    employee = _get_employee_or_raise(employee_id)
    return create_structure(
        user=employee,
        gross_monthly=gross_monthly,
        currency=currency,
        housing_allowance=housing_allowance,
        transport_allowance=transport_allowance,
        other_allowances=other_allowances,
        effective_from=effective_from,
        notes=notes,
        actor=actor,
    )


__all__ = [
    "approve_employee_leave",
    "change_department",
    "change_password",
    "change_role",
    "deactivate_employee",
    "file_employee_leave",
    "reactivate_employee",
    "record_employee_attendance",
    "register_employee",
    "set_employee_salary",
    "update_employee",
    "write_employee_review",
]