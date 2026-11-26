"""
hr/selectors/salary_structure_selectors.py
==========================================

Read-side helpers for SalaryStructure.

Salary data is classified. The view layer is responsible for enforcing
that only roles with HRPermission.VIEW_SALARY can reach these
selectors. The selectors themselves are agnostic to the caller.
"""
from hr.models import SalaryStructure


def list_structures(*, filters=None):
    """Return a filtered, eager-loaded SalaryStructure queryset.

    Accepted filter keys:
        user      — user UUID
        is_active — "true" for current, "false" for superseded history
    """
    qs = SalaryStructure.objects.select_related("user")

    if not filters:
        return qs

    if user := filters.get("user"):
        qs = qs.for_user(user)
    if filters.get("is_active") in ("true", "True", True):
        qs = qs.active()
    elif filters.get("is_active") in ("false", "False", False):
        qs = qs.superseded()

    return qs


def get_structure(*, structure_id):
    return (
        SalaryStructure.objects
        .select_related("user")
        .filter(pk=structure_id)
        .first()
    )


def current_for_user(*, user_id):
    """The single active salary structure for a user, or None."""
    return SalaryStructure.objects.current_for_user(user_id)