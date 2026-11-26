"""
applications/employee/selectors.py
==================================

Read-side helpers for the Employee application.

Design rule
-----------
The Employee application speaks in ``User`` rows that represent staff
members. It does not filter by ``is_superuser`` — some deployments
run with a superuser account that is also a staff member (the
Director). Filtering that out would hide them from reports.

All functions are pure: no writes, no audit, no side effects.
"""
from accounts.models import Department, Role, User


# =============================================================================
# INTERNAL HELPERS
# =============================================================================

def _employees_queryset():
    """Base queryset of staff members with eager-loaded relations.

    Excludes Django's superuser-only bootstrap accounts only if they
    have no ``role`` assigned — those are typically CLI-only shells
    and are not part of the org chart. A superuser WITH a role is a
    real employee (e.g. the Director's admin account).
    """
    return (
        User.objects
        .filter(role__isnull=False)   # must have a role to be on the org chart
        .select_related("role", "department")
    )


# =============================================================================
# PUBLIC SELECTORS
# =============================================================================

def list_employees(*, filters=None):
    """Return the staff queryset, optionally filtered.

    Parameters
    ----------
    filters : dict, optional
        Accepted keys:
            role_slug    — filter by exact role (e.g. "presenter")
            department   — filter by department UUID
            active_only  — truthy to include only is_active_staff=True
            search       — substring on username, first_name, last_name, email

    Returns
    -------
    QuerySet of User rows.
    """
    qs = _employees_queryset()

    if not filters:
        return qs

    if role_slug := filters.get("role_slug"):
        qs = qs.filter(role__name=role_slug)

    if department := filters.get("department"):
        qs = qs.filter(department_id=department)

    if filters.get("active_only") in ("true", "True", True):
        qs = qs.filter(is_active_staff=True)

    if term := filters.get("search"):
        from django.db.models import Q
        qs = qs.filter(
            Q(username__icontains=term)
            | Q(first_name__icontains=term)
            | Q(last_name__icontains=term)
            | Q(email__icontains=term)
        )

    return qs


def get_employee(*, employee_id):
    """Return one staff member by ID, or None.

    Returns None if the id resolves to a User without a role — that
    account exists but is not on the org chart.
    """
    return _employees_queryset().filter(pk=employee_id).first()


def employees_by_department(*, department_id):
    """All staff assigned to a department."""
    return _employees_queryset().filter(department_id=department_id)


def employees_by_role(*, role_slug):
    """All staff with a specific role."""
    return _employees_queryset().filter(role__name=role_slug)


def active_employees():
    """All staff with an active employment status."""
    return _employees_queryset().filter(is_active_staff=True)


def list_departments(*, active_only=True):
    """Return Department rows, optionally filtered to active ones.

    Departments are configuration, not workflow — no soft-delete
    filter is applied beyond the model's own behaviour."""
    qs = Department.objects.all()
    if active_only:
        qs = qs.filter(is_active=True)
    return qs


def list_roles():
    """Return all seeded Role rows.

    Roles are seeded via the seed_roles management command; the API
    never creates them."""
    return Role.objects.all().order_by("name")


__all__ = [
    "active_employees",
    "employees_by_department",
    "employees_by_role",
    "get_employee",
    "list_departments",
    "list_employees",
    "list_roles",
]