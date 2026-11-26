"""
core/constants/roles/__init__.py
================================

Public API of the roles package. Everything downstream imports from
``core.constants.roles`` (this module), not from the individual files.

    from core.constants.roles import APPROVERS, ROLE_TIERS, RoleDomain

Order matters: `roles` must be imported first (it defines the slugs);
every other module in this package depends on it.
"""
# --- Foundational: must come first -------------------------------------------
from core.constants.roles.roles import ALL_ROLES, RoleDomain  # noqa: F401

# --- Assignment rules --------------------------------------------------------
from core.constants.roles.assignable_roles import (  # noqa: F401
    ASSIGNABLE_ROLES,
    get_assignable_roles,
)

# --- Default flags (consumed by seed_roles) ----------------------------------
from core.constants.roles.default_role_permissions import (  # noqa: F401
    DEFAULT_ROLE_PERMISSIONS,
)

# --- Human-readable labels ---------------------------------------------------
from core.constants.roles.display_names import ROLE_DISPLAY_NAMES  # noqa: F401

# --- Mutation guards ---------------------------------------------------------
from core.constants.roles.protected_roles import (  # noqa: F401
    PROTECTED_ROLES,
    is_protected,
)

# --- Domain mapping ----------------------------------------------------------
from core.constants.roles.role_domains import (  # noqa: F401
    ROLE_DOMAINS,
    get_role_domain,
    get_roles_in_domain,
)

# --- Named groups (used with InRoleGroup in DRF views) -----------------------
from core.constants.roles.role_groups import (  # noqa: F401
    APPROVERS,
    COMMERCIAL,
    DEPARTMENT_HEADS,
    EDITORIAL,
    EXECUTIVE,
    FINANCIAL_REVIEWERS,
    FRONT_DESK,
    MANAGEMENT,
    PAYMENT_EXECUTORS,
    PROGRAM_AUTHORITIES,
    READ_ONLY,
    SUPPORT,
    TECHNICAL,
)

# --- Numeric seniority -------------------------------------------------------
from core.constants.roles.role_tiers import ROLE_TIERS, get_highest_tier  # noqa: F401


__all__ = [
    # --- Aggregate & enums ---
    "ALL_ROLES",
    "RoleDomain",
    # --- Assignment ---
    "ASSIGNABLE_ROLES",
    "get_assignable_roles",
    # --- Defaults ---
    "DEFAULT_ROLE_PERMISSIONS",
    # --- Display ---
    "ROLE_DISPLAY_NAMES",
    # --- Protection ---
    "PROTECTED_ROLES",
    "is_protected",
    # --- Domain ---
    "ROLE_DOMAINS",
    "get_role_domain",
    "get_roles_in_domain",
    # --- Groups ---
    "APPROVERS",
    "COMMERCIAL",
    "DEPARTMENT_HEADS",
    "EDITORIAL",
    "EXECUTIVE",
    "FINANCIAL_REVIEWERS",
    "FRONT_DESK",
    "MANAGEMENT",
    "PAYMENT_EXECUTORS",
    "PROGRAM_AUTHORITIES",
    "READ_ONLY",
    "SUPPORT",
    "TECHNICAL",
    # --- Tiers ---
    "ROLE_TIERS",
    "get_highest_tier",
]