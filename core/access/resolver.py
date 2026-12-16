"""core/access/resolver.py — what a user may do.

Effective access = role defaults (capabilities.py)
                   → role overrides saved in Settings (RolePermission)
                   → this user's overrides (UserPermission).
Superusers have everything.

Results are cached on the user object together with a version number
that every override change bumps, so a toggle in Settings applies on
the next request.
"""
from __future__ import annotations

import itertools

from core.access.capabilities import CAPABILITIES, CAPABILITY_CODES

_version_counter = itertools.count(1)
_ACCESS_VERSION = next(_version_counter)


def bump_access_version():
    """Call after any override change, so cached results are recomputed."""
    global _ACCESS_VERSION
    _ACCESS_VERSION = next(_version_counter)


def _role_overrides(role_names):
    from accounts.models import RolePermission

    return dict(
        ((name, code), granted)
        for name, code, granted in RolePermission.objects.filter(
            role__name__in=role_names
        ).values_list("role__name", "code", "granted")
    )


def role_capabilities(role_name, overrides=None):
    """Codes the role has: its defaults, then saved role overrides.
    Returns {code: (granted, source)} with source 'default' or 'role'."""
    if overrides is None:
        overrides = _role_overrides([role_name])
    out = {}
    for cap in CAPABILITIES:
        key = (role_name, cap.code)
        if key in overrides:
            out[cap.code] = (overrides[key], "role")
        else:
            out[cap.code] = (role_name in cap.default_roles, "default")
    return out


def effective_capabilities(user):
    """frozenset of capability codes this user has."""
    if user is None or not getattr(user, "is_authenticated", False) or not getattr(user, "is_active", True):
        return frozenset()
    if not getattr(user, "is_superuser", False) and not getattr(user, "has_system_access", True):
        return frozenset()
    cached = getattr(user, "_capability_cache", None)
    if cached and cached[0] == _ACCESS_VERSION:
        return cached[1]

    if getattr(user, "is_superuser", False):
        codes = CAPABILITY_CODES
    else:
        roles = list(getattr(user, "active_role_slugs", ()) or ())
        overrides = _role_overrides(roles) if roles else {}
        granted = set()
        for role in roles:
            granted |= {c for c, (ok, _) in role_capabilities(role, overrides).items() if ok}
        if getattr(user, "pk", None):
            from accounts.models import UserPermission

            for code, ok in UserPermission.objects.filter(
                user_id=user.pk, is_deleted=False, permission_code__in=CAPABILITY_CODES,
            ).values_list("permission_code", "granted"):
                if ok:
                    granted.add(code)
                else:
                    granted.discard(code)
        codes = frozenset(granted)

    try:
        user._capability_cache = (_ACCESS_VERSION, codes)
    except AttributeError:
        pass
    return codes


def user_has_capability(user, code):
    return code in effective_capabilities(user)
