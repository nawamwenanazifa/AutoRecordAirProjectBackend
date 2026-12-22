"""
core/constants/roles/roles.py
=============================

Canonical role slugs for AutoRecords Air.

This is the *single source of truth* for role identifiers. Every other
role file (display names, tiers, groups, permissions) imports its slugs
from here. Every module that gates access on a role imports from here.

NEVER hardcode a role string anywhere else in the codebase. If you type
the literal "director" outside this file, you are creating a bug.

Sources
-------
- §3 Departments Structure
- §4 RBAC table (7 roles)
- Requisition module §5/§7 (adds ACCOUNTANT, distinct from FINANCE)
- HR module §2.D (adds HR_OFFICER as the module owner)
- §3 "Other Operational Units" (adds the operational roles)

Adding a new role
-----------------
1. Add the slug constant below (alphabetical within its domain block).
2. Add it to ALL_ROLES.
3. Add it to __all__.
4. Add its display name in display_names.py.
5. Add its tier in role_tiers.py.
6. Add its domain in role_domains.py.
7. Add its default flags in default_role_permissions.py.
8. Add it to any relevant role_groups.py group.
9. Add it to the relevant ASSIGNABLE_ROLES list.
10. Run: python manage.py seed_roles

Never rename a slug once it has shipped. Add a migration-safe alias
instead. Role slugs end up in seed data, permission checks, and audit
logs — renaming breaks all three silently.
"""
from django.db import models


# =============================================================================
# ROLE DOMAINS
# =============================================================================

class RoleDomain(models.TextChoices):
    """
    Functional category of a role. Used for grouping in the admin UI,
    for departmental reports, and for coarse domain-level checks.

    A role belongs to exactly one domain. A user with one role has one
    domain. This is deliberately simpler than a many-to-many domain
    relationship — the spec does not require cross-domain users.
    """
    EXECUTIVE   = "executive",   "Executive"
    SYSTEM      = "system",      "System"
    FINANCE     = "finance",     "Finance"
    PROGRAMS    = "programs",    "Programs"
    EDITORIAL   = "editorial",   "Editorial"
    COMMERCIAL  = "commercial",  "Commercial"
    TECHNICAL   = "technical",   "Technical"
    SUPPORT     = "support",     "Support"


# =============================================================================
# EXECUTIVE / GOVERNANCE
# -----------------------------------------------------------------------------
# Top-level authority. These roles see everything the station does.
# DIRECTOR: final authority, only role that authorizes payments.
# STATION_MANAGER: full operational view, approves requisitions.
# =============================================================================

DIRECTOR          = "director"
STATION_MANAGER   = "station_manager"


# =============================================================================
# SYSTEM
# -----------------------------------------------------------------------------
# Technical authority — owns users, roles, audit logs, system config.
# NOT an operational role; ADMIN should not approve business workflows
# unless explicitly granted alongside an operational role.
# =============================================================================

ADMIN             = "admin"


# =============================================================================
# FINANCE
# -----------------------------------------------------------------------------
# Three distinct finance roles, kept separate to preserve segregation of
# duties (see Requisition module §5/§7):
#   FINANCE_MANAGER  — department head, approves finance workflows
#   FINANCE          — reviews and recommends spending; confirms payments
#   ACCOUNTANT       — executes authorized payments; NEVER approves
# =============================================================================

FINANCE_MANAGER   = "finance_manager"
FINANCE           = "finance"
ACCOUNTANT        = "accountant"


# =============================================================================
# PROGRAMS
# -----------------------------------------------------------------------------
# Program production and delivery (§2.B):
#   PROGRAMS_DIRECTOR — approves program scheduling (§2.E step 6)
#   PRODUCER          — creates and manages programs
#   PRESENTER         — on-air talent; view assigned programs only
# =============================================================================

PROGRAMS_DIRECTOR = "programs_director"
PRODUCER          = "producer"
PRODUCTION_MANAGER = "production_manager"
PRESENTER         = "presenter"


# =============================================================================
# EDITORIAL
# -----------------------------------------------------------------------------
# News and current affairs content (§2.B "News" category):
#   NEWS_EDITOR — approves editorial content
#   REPORTER    — files stories; can create but not publish
# =============================================================================

NEWS_EDITOR       = "news_editor"
REPORTER          = "reporter"


# =============================================================================
# COMMERCIAL
# -----------------------------------------------------------------------------
# Client-facing revenue generation (§2.A):
#   SALES_MANAGER     — oversees client acquisition
#   MARKETING_OFFICER — executes campaigns; no approval authority
# =============================================================================

SALES_MANAGER     = "sales_manager"
MARKETING_OFFICER = "marketing_officer"


# =============================================================================
# TECHNICAL
# -----------------------------------------------------------------------------
# Broadcast engineering and infrastructure:
#   BROADCAST_ENGINEER — manages transmission equipment and signal
# =============================================================================

BROADCAST_ENGINEER = "broadcast_engineer"


# =============================================================================
# SUPPORT
# -----------------------------------------------------------------------------
# Cross-functional administrative roles:
#   HR_OFFICER — owns the HR module (§2.D)
#   RECEPTION  — front desk; registers clients, generates invoices (§2.E step 1)
# =============================================================================

HR_OFFICER        = "hr_officer"
RECEPTION         = "reception"


# =============================================================================
# CLIENT PORTAL
# -----------------------------------------------------------------------------
# Not a station role, so it is deliberately not in ALL_ROLES: staff are never
# given it. A client's login gets it, together with the link to their client
# record, on the client's page (clients/services/portal_login_service.py).
# =============================================================================

CLIENT            = "client"


# =============================================================================
# AGGREGATE SET
# -----------------------------------------------------------------------------
# Every other file imports ALL_ROLES to iterate. Never build your own
# list of role slugs — import this. If ALL_ROLES is wrong, every check
# that validates against it is wrong too.
# =============================================================================

ALL_ROLES = frozenset({
    # Executive
    DIRECTOR,
    STATION_MANAGER,
    # System
    ADMIN,
    # Finance
    FINANCE_MANAGER,
    FINANCE,
    ACCOUNTANT,
    # Programs
    PROGRAMS_DIRECTOR,
    PRODUCER,
    PRODUCTION_MANAGER,
    PRESENTER,
    # Editorial
    NEWS_EDITOR,
    REPORTER,
    # Commercial
    SALES_MANAGER,
    MARKETING_OFFICER,
    # Technical
    BROADCAST_ENGINEER,
    # Support
    HR_OFFICER,
    RECEPTION,
})


# =============================================================================
# PUBLIC EXPORTS
# =============================================================================

__all__ = [
    # Aggregate
    "ALL_ROLES",
    "RoleDomain",
    # Client portal
    "CLIENT",
    # Executive
    "DIRECTOR",
    "STATION_MANAGER",
    # System
    "ADMIN",
    # Finance
    "FINANCE_MANAGER",
    "FINANCE",
    "ACCOUNTANT",
    # Programs
    "PROGRAMS_DIRECTOR",
    "PRODUCER",
    "PRODUCTION_MANAGER",
    "PRESENTER",
    # Editorial
    "NEWS_EDITOR",
    "REPORTER",
    # Commercial
    "SALES_MANAGER",
    "MARKETING_OFFICER",
    # Technical
    "BROADCAST_ENGINEER",
    # Support
    "HR_OFFICER",
    "RECEPTION",
]