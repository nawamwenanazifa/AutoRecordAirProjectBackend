"""core/constants/roles/protected_roles.py — roles only admins can assign/delete."""
from core.constants.roles.roles import ADMIN, DIRECTOR

PROTECTED_ROLES = frozenset({ADMIN, DIRECTOR})


def is_protected(role_slug):
    return role_slug in PROTECTED_ROLES


__all__ = ["PROTECTED_ROLES", "is_protected"]