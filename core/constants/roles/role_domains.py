"""
core/constants/roles/role_domains.py
====================================

Maps each role slug to its RoleDomain. Used for grouping in the admin
UI, departmental reports, and coarse domain-level permission checks.

Adding a new role: add an entry to ROLE_DOMAINS here, after adding the
slug in roles.py. A test asserts every slug in ALL_ROLES has a domain.
"""
from core.constants.roles.roles import (
    ACCOUNTANT,
    ADMIN,
    BROADCAST_ENGINEER,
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


# =============================================================================
# SLUG -> DOMAIN MAP
# =============================================================================

ROLE_DOMAINS = {
    DIRECTOR: RoleDomain.EXECUTIVE,
    STATION_MANAGER: RoleDomain.EXECUTIVE,
    ADMIN: RoleDomain.SYSTEM,
    FINANCE_MANAGER: RoleDomain.FINANCE,
    FINANCE: RoleDomain.FINANCE,
    ACCOUNTANT: RoleDomain.FINANCE,
    PROGRAMS_DIRECTOR: RoleDomain.PROGRAMS,
    PRODUCER: RoleDomain.PROGRAMS,
    PRODUCTION_MANAGER: RoleDomain.PROGRAMS,
    PRESENTER: RoleDomain.PROGRAMS,
    NEWS_EDITOR: RoleDomain.EDITORIAL,
    REPORTER: RoleDomain.EDITORIAL,
    SALES_MANAGER: RoleDomain.COMMERCIAL,
    MARKETING_OFFICER: RoleDomain.COMMERCIAL,
    BROADCAST_ENGINEER: RoleDomain.TECHNICAL,
    HR_OFFICER: RoleDomain.SUPPORT,
    RECEPTION: RoleDomain.SUPPORT,
}


# =============================================================================
# HELPERS
# =============================================================================

def get_role_domain(role_slug):
    """Return the RoleDomain for a slug, or None if unknown."""
    return ROLE_DOMAINS.get(role_slug)


def get_roles_in_domain(domain):
    """Return all role slugs belonging to a given RoleDomain."""
    return frozenset(slug for slug, d in ROLE_DOMAINS.items() if d == domain)


__all__ = ["ROLE_DOMAINS", "get_role_domain", "get_roles_in_domain"]