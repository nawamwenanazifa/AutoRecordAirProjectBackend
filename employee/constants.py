"""
applications/employee/constants.py
==================================

Enums and helpers specific to the Employee application.

What this file does
-------------------
Re-exports the role slugs, tier helpers, group definitions, and HR
enums from the underlying modules, so a caller of the Employee
application doesn't need to import from ``accounts`` or ``hr``.

Spec reference
--------------
§2.D — Staff registration, roles, departments.
§3 — Departments structure.
§4 — Role-based access control (7 roles + extensions).
"""
# --- Roles (§4) -------------------------------------------------------------
from core.constants.roles import (
    ALL_ROLES,
    ROLE_DISPLAY_NAMES,
    ROLE_TIERS,
    get_assignable_roles,
    get_highest_tier,
)

# --- HR enums (§2.D) --------------------------------------------------------
from hr.constants import (
    AttendanceStatus,
    LeaveStatus,
    LeaveType,
    PerformanceRating,
)


# =============================================================================
# EMPLOYEE-LEVEL HELPERS
# -----------------------------------------------------------------------------
# Small conveniences the Employee application exposes over the
# underlying role system.
# =============================================================================

class EmploymentStatus:
    """A staff member's employment state.

    Distinct from login access (``is_active``): a user can have an
    active login while being on long-term leave, or a disabled login
    while still technically employed during an offboarding period.
    The Employee application treats ``is_active_staff`` as the
    authoritative employment signal.
    """

    ACTIVE = True
    INACTIVE = False


class RoleTier:
    """Numeric seniority bands, re-exported for callers that want to
    group roles without touching the underlying module.

    The exact numbers live in ``core.constants.roles.role_tiers``.
    This class exists so the Employee application can express the
    bands in domain terms.
    """

    EXECUTIVE = 900     # Director, Administrator
    TOP_OPERATIONS = 800  # Station Manager
    DEPARTMENT_HEAD = 400  # Finance Manager, Programs Director, etc.
    SENIOR_OFFICER = 300  # Finance, Accountant, Producer, HR Officer
    OFFICER = 200       # Marketing Officer, Reporter
    FRONT_LINE = 100    # Presenter, Reception


__all__ = [
    "ALL_ROLES",
    "AttendanceStatus",
    "EmploymentStatus",
    "LeaveStatus",
    "LeaveType",
    "PerformanceRating",
    "ROLE_DISPLAY_NAMES",
    "ROLE_TIERS",
    "RoleTier",
    "get_assignable_roles",
    "get_highest_tier",
]