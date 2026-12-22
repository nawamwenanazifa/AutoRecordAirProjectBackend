"""
core/constants/roles/__init__.py
================================

Public API of the roles package.

Downstream code imports from ``core.constants.roles`` (this module),
never from the individual files.

Two import styles are supported:

    from core.constants.roles import ALL_ROLES, RoleDomain
    from core.constants.roles import ADMIN, DIRECTOR, STATION_MANAGER

Order matters: ``roles`` must be imported first (it defines the slugs);
every other module in this package depends on it.
"""
# --- Foundational: must come first -------------------------------------------
from core.constants.roles.roles import (  # noqa: F401
    ACCOUNTANT,
    ADMIN,
    ALL_ROLES,
    BROADCAST_ENGINEER,
    CLIENT,
    DIRECTOR,
    FINANCE,
    FINANCE_MANAGER,
    HR_OFFICER,
    MARKETING_OFFICER,
    NEWS_EDITOR,
    PRESENTER,
    PRODUCER,
    PRODUCTION_MANAGER,
    PROGRAMS_DIRECTOR,
    RECEPTION,
    REPORTER,
    RoleDomain,
    SALES_MANAGER,
    STATION_MANAGER,
)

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
    # --- Individual slugs ---
    "ACCOUNTANT",
    "ADMIN",
    "BROADCAST_ENGINEER",
    "CLIENT",
    "DIRECTOR",
    "FINANCE",
    "FINANCE_MANAGER",
    "HR_OFFICER",
    "MARKETING_OFFICER",
    "NEWS_EDITOR",
    "PRESENTER",
    "PRODUCER",
    "PRODUCTION_MANAGER",
    "PROGRAMS_DIRECTOR",
    "RECEPTION",
    "REPORTER",
    "SALES_MANAGER",
    "STATION_MANAGER",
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