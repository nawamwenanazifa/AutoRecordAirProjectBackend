"""
core/constants/roles/role_tiers.py
==================================

Numeric seniority per role. Higher = more senior.

Used by core.permissions.base.HasMinimumRoleTier and the MinimumTier
factory. Example:

    from core.permissions.base import MinimumTier
    permission_classes = [MinimumTier(600)]  # Station Manager and above

Tier bands
----------
    900  Executive / System
    800  Top operations
    400  Department heads
    300  Senior officers
    200  Officers
    100  Front-line staff

Adding a new role: add its tier here, after adding the slug in roles.py
and the display name in display_names.py. A test asserts every slug in
ALL_ROLES has a tier.

Why numeric tiers instead of role hierarchy checks?
---------------------------------------------------
Comparing numbers is simpler, more testable, and stable against role
renames. Adding a role between two existing ones is a matter of
picking a number in the gap — no code elsewhere changes.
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
    SALES_MANAGER,
    STATION_MANAGER,
)


# =============================================================================
# SLUG -> TIER MAP
# =============================================================================

ROLE_TIERS = {
    # --- Executive / System ---
    DIRECTOR: 900,
    ADMIN: 900,
    STATION_MANAGER: 800,

    # --- Department heads ---
    FINANCE_MANAGER: 400,
    PROGRAMS_DIRECTOR: 400,
    NEWS_EDITOR: 400,
    SALES_MANAGER: 400,

    # --- Senior officers ---
    FINANCE: 300,
    ACCOUNTANT: 300,
    PRODUCER: 300,
    PRODUCTION_MANAGER: 400,
    HR_OFFICER: 300,
    BROADCAST_ENGINEER: 300,

    # --- Officers ---
    MARKETING_OFFICER: 200,
    REPORTER: 200,

    # --- Front-line ---
    PRESENTER: 100,
    RECEPTION: 100,
}


# =============================================================================
# HELPERS
# =============================================================================

def get_highest_tier(role_slugs):
    """Return the highest tier among a collection of role slugs.

    Returns 0 if the collection is empty or contains only unknown slugs.
    Used by HasMinimumRoleTier to decide access.
    """
    if not role_slugs:
        return 0
    return max((ROLE_TIERS.get(slug, 0) for slug in role_slugs), default=0)


__all__ = ["ROLE_TIERS", "get_highest_tier"]