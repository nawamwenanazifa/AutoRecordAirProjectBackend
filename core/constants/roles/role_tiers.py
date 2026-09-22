"""
core/constants/roles/role_tiers.py

Numeric seniority tiers backing HasMinimumRoleTier / MinimumTier()
checks (core/permissions/base.py) and the requisition escalation
ladder (spec: Requestor -> Finance -> Station Manager -> Director).
Higher = more senior. Gaps are deliberate - leave room to insert a
role later without renumbering everything.

Accountant sits above Finance's review tier but below Station
Manager's approval tier - it's a specialised execution role, not a
step up the approval chain. Accountant never approves a requisition;
Accountant only records that a Director-already-authorized payment
was executed (spec section 5: "Director authorizes -> System notifies
Accountant -> Accountant executes payment").
"""
from core.constants.roles.roles import (
    ACCOUNTANT,
    ADMIN,
    DIRECTOR,
    FINANCE,
    PRESENTER,
    PROGRAMS_DIRECTOR,
    RECEPTION,
    STATION_MANAGER,
)

ROLE_TIERS = {
    PRESENTER: 100,
    RECEPTION: 200,
    FINANCE: 400,
    ACCOUNTANT: 450,
    PROGRAMS_DIRECTOR: 500,
    STATION_MANAGER: 700,
    DIRECTOR: 800,
    ADMIN: 900,
}


def get_highest_tier(role_slugs) -> int:
    """Return the highest tier among the given role slugs, or 0 if
    none are recognised."""
    if not role_slugs:
        return 0
    return max(ROLE_TIERS.get(slug, 0) for slug in role_slugs)


__all__ = ["ROLE_TIERS", "get_highest_tier"]