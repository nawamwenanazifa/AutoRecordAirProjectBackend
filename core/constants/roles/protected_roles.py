"""core/constants/roles/protected_roles.py — roles that can't be
deleted or bulk-edited from the API, only from the Django admin or
migrations."""
from core.constants.roles.roles import ADMIN, DIRECTOR

PROTECTED_ROLES = frozenset({ADMIN, DIRECTOR})

__all__ = ["PROTECTED_ROLES"]