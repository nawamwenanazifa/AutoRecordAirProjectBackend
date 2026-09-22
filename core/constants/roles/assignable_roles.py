"""
core/constants/roles/assignable_roles.py

Which roles a given role is allowed to assign to someone else during
staff registration (spec section 2.D). Admins can assign anything;
everyone else has a narrower list.
"""
from core.constants.roles.roles import ADMIN, ALL_ROLES, DIRECTOR, STATION_MANAGER

ASSIGNABLE_ROLES = {
    ADMIN: ALL_ROLES,
    DIRECTOR: ALL_ROLES - {ADMIN},
    STATION_MANAGER: ALL_ROLES - {ADMIN, DIRECTOR},
}


def get_assignable_roles(assigner_role_slug: str) -> frozenset:
    return frozenset(ASSIGNABLE_ROLES.get(assigner_role_slug, frozenset()))


__all__ = ["ASSIGNABLE_ROLES", "get_assignable_roles"]