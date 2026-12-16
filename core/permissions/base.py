"""core/permissions/base.py — runtime DRF permission classes for RBAC."""
from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any, ClassVar

from django.core.exceptions import ImproperlyConfigured
from rest_framework.permissions import SAFE_METHODS, BasePermission

from core.constants.roles.role_tiers import get_highest_tier
from core.exceptions import PermissionDenied as AppPermissionDenied

logger = logging.getLogger(__name__)

PermissionLike = "str | Any"


def _is_active_user(user):
    return bool(user is not None
                and getattr(user, "is_authenticated", False)
                and getattr(user, "is_active", True))


def _normalize_code(permission):
    code = getattr(permission, "value", permission)
    if not isinstance(code, str) or not code.strip():
        raise ImproperlyConfigured(f"Permission code must be a non-empty string. Got {code!r}.")
    return code.strip()


def _validate_known(code):
    # Permission codes are the capabilities in core/access/capabilities.py,
    # the same list Settings edits.
    from core.access import get_capability

    if get_capability(code) is None:
        raise ImproperlyConfigured(
            f"Unknown permission code {code!r}. Add it to core/access/capabilities.py."
        )


def _role_slugs(user):
    if not _is_active_user(user):
        return frozenset()
    slugs = getattr(user, "active_role_slugs", ())
    if isinstance(slugs, str):
        return frozenset([slugs])
    try:
        return frozenset(str(s) for s in slugs if s)
    except TypeError:
        return frozenset()


def _permission_codes(user):
    if not _is_active_user(user):
        return frozenset()
    codes = getattr(user, "compiled_permissions", ())
    try:
        return frozenset(str(c) for c in codes if c)
    except TypeError:
        return frozenset()


def _log_denial(request, view, reason):
    user = getattr(request, "user", None)
    logger.warning(
        "Permission denied | user=%s | method=%s | path=%s | view=%s | reason=%s",
        getattr(user, "id", "anonymous"),
        getattr(request, "method", "UNKNOWN"),
        getattr(request, "path", "UNKNOWN"),
        view.__class__.__name__ if view else "UnknownView",
        reason,
    )


class BaseAppPermission(BasePermission):
    message: ClassVar[str] = "You do not have permission to perform this action."
    raise_exception: ClassVar[bool] = False

    def deny(self, request, view, reason=None, *, code="PERMISSION_DENIED", extra=None):
        denial_reason = reason or self.message
        self.message = denial_reason
        _log_denial(request, view, denial_reason)
        if self.raise_exception:
            raise AppPermissionDenied(message=denial_reason, code=code, extra=extra)
        return False


class IsAuthenticatedAndActive(BaseAppPermission):
    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not _is_active_user(user):
            return self.deny(request, view, "Authentication required.")
        return True


class IsSuperUser(BaseAppPermission):
    """Allows access ONLY to Django superusers (DTL / Developers).
    Used for System-level actions like creating Companies."""
    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not _is_active_user(user):
            return self.deny(request, view, "Authentication required.")
        if not getattr(user, "is_superuser", False):
            return self.deny(request, view, "Only system administrators can access this.")
        return True


class HasActiveRole(BaseAppPermission):
    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not _is_active_user(user):
            return self.deny(request, view, "Authentication required.")
        if not _role_slugs(user):
            return self.deny(request, view, "No active role assigned.")
        return True


class HasAnyRoleSlug(BaseAppPermission):
    required_roles: ClassVar[Sequence[str]] = ()

    def has_permission(self, request, view):
        if not self.required_roles:
            raise ImproperlyConfigured(
                f"[{self.__class__.__name__}] must define required_roles."
            )
        user = getattr(request, "user", None)
        if not _is_active_user(user):
            return self.deny(request, view, "Authentication required.")
        if _role_slugs(user).intersection(self.required_roles):
            return True
        return self.deny(request, view, "Your active role does not allow this action.")


class HasRoleOrSuperuser(HasAnyRoleSlug):
    """Like HasAnyRoleSlug, but a Django superuser always passes.

    Superusers are the developers/system owners who set the station up;
    without this, a fresh install with only a superuser cannot reach
    any role-gated endpoint.
    """

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if _is_active_user(user) and getattr(user, "is_superuser", False):
            return True
        return super().has_permission(request, view)


def RoleRequired(*roles):
    """Permission class factory: the user must hold one of ``roles``
    (or be a superuser). Accepts slugs and/or role groups (sets)."""
    flat = []
    for r in roles:
        if isinstance(r, (set, frozenset, list, tuple)):
            flat.extend(r)
        else:
            flat.append(r)
    if not flat:
        raise ImproperlyConfigured("RoleRequired needs at least one role.")
    name = "RoleRequired_" + "_".join(sorted(flat))[:60]
    return type(name, (HasRoleOrSuperuser,), {"required_roles": tuple(sorted(set(flat)))})


class HasCapability(BaseAppPermission):
    """The user must have ``required_capability`` (core/access): role
    defaults plus the overrides saved in Settings. Superusers pass."""

    required_capability: ClassVar[str] = ""

    def has_permission(self, request, view):
        from core.access import user_has_capability

        user = getattr(request, "user", None)
        if not _is_active_user(user):
            return self.deny(request, view, "Authentication required.")
        if user_has_capability(user, self.required_capability):
            return True
        return self.deny(
            request, view, "Your access rights do not allow this action.",
            code="CAPABILITY_REQUIRED", extra={"required_capability": self.required_capability},
        )


def Capability(code):
    """Permission class factory for one capability code (core/access)."""
    from core.access import get_capability

    if get_capability(code) is None:
        raise ImproperlyConfigured(f"Unknown capability {code!r}. Add it to core/access/capabilities.py.")
    name = "Capability_" + code.replace(".", "_")
    return type(name, (HasCapability,), {"required_capability": code})


def InRoleGroup(role_group):
    if not role_group:
        raise ImproperlyConfigured("Role group cannot be empty.")
    return type(
        "InRoleGroup",
        (HasAnyRoleSlug,),
        {"required_roles": tuple(role_group)},
    )


class HasMinimumRoleTier(BaseAppPermission):
    required_tier: ClassVar[int] = 0

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not _is_active_user(user):
            return self.deny(request, view, "Authentication required.")
        role_slugs = _role_slugs(user)
        if not role_slugs:
            return self.deny(request, view, "No active role assigned.")
        if get_highest_tier(role_slugs) < self.required_tier:
            return self.deny(request, view, "Your role level does not allow this action.")
        return True


def MinimumTier(tier):
    if tier < 0:
        raise ImproperlyConfigured("Minimum role tier cannot be negative.")
    return type(f"MinimumTier{tier}", (HasMinimumRoleTier,), {"required_tier": tier})


class HasPermissionCode(BaseAppPermission):
    required_permission: ClassVar[Any] = None

    def has_permission(self, request, view):
        if self.required_permission is None:
            raise ImproperlyConfigured(
                f"[{self.__class__.__name__}] must define required_permission."
            )
        code = _normalize_code(self.required_permission)
        _validate_known(code)
        user = getattr(request, "user", None)
        if not _is_active_user(user):
            return self.deny(request, view, "Authentication required.")
        if code not in _permission_codes(user):
            return self.deny(request, view, "Your role does not grant the required permission.",
                             extra={"required_permission": code})
        return True


def Permission(required_permission):
    code = _normalize_code(required_permission)
    _validate_known(code)
    name = f"Permission_{code.replace('.', '_').replace('-', '_')}"
    return type(name, (HasPermissionCode,), {"required_permission": code})


class IsOwnerOrHasPermission(BaseAppPermission):
    owner_field: ClassVar[str] = "created_by"
    fallback_permission: ClassVar[Any] = None

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not _is_active_user(user):
            return self.deny(request, view, "Authentication required.")
        return True

    def has_object_permission(self, request, view, obj):
        user = getattr(request, "user", None)
        owner = getattr(obj, self.owner_field, None)
        if owner is not None and owner == user:
            return True
        if self.fallback_permission is not None:
            code = _normalize_code(self.fallback_permission)
            _validate_known(code)
            if code in _permission_codes(user):
                return True
        return self.deny(
            request, view,
            "You can only access your own records unless your role grants broader access.",
        )


class IsNotRequestOwner(BaseAppPermission):
    """Blocks self-approval. Combine with a real permission via AllOf."""

    owner_field: ClassVar[str] = "created_by"

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not _is_active_user(user):
            return self.deny(request, view, "Authentication required.")
        return True

    def has_object_permission(self, request, view, obj):
        user = getattr(request, "user", None)
        owner = getattr(obj, self.owner_field, None)
        if owner is not None and owner == user:
            return self.deny(
                request, view,
                "You cannot approve or action your own request.",
                code="CANNOT_ACT_ON_OWN_REQUEST",
            )
        return True


class HasDepartmentAccess(BaseAppPermission):
    department_field: ClassVar[str] = "department"
    bypass_permission: ClassVar[Any] = None

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if not _is_active_user(user):
            return self.deny(request, view, "Authentication required.")
        return True

    def has_object_permission(self, request, view, obj):
        user = getattr(request, "user", None)
        if self.bypass_permission is not None:
            code = _normalize_code(self.bypass_permission)
            _validate_known(code)
            if code in _permission_codes(user):
                return True
        obj_department = getattr(obj, self.department_field, None)
        if obj_department is None:
            return True
        if obj_department == getattr(user, "department", None):
            return True
        return self.deny(request, view, "This record belongs to a different department.")


class AllOf(BaseAppPermission):
    permission_classes: ClassVar[Sequence[Any]] = ()

    def has_permission(self, request, view):
        for pc in self.permission_classes:
            perm = pc() if isinstance(pc, type) else pc
            if not perm.has_permission(request, view):
                return self.deny(request, view, str(getattr(perm, "message", self.message)))
        return True

    def has_object_permission(self, request, view, obj):
        for pc in self.permission_classes:
            perm = pc() if isinstance(pc, type) else pc
            check = getattr(perm, "has_object_permission", None)
            if check and not check(request, view, obj):
                return self.deny(request, view, str(getattr(perm, "message", self.message)))
        return True


class AnyOf(BaseAppPermission):
    permission_classes: ClassVar[Sequence[Any]] = ()

    def has_permission(self, request, view):
        for pc in self.permission_classes:
            perm = pc() if isinstance(pc, type) else pc
            if perm.has_permission(request, view):
                return True
        return self.deny(request, view, "You do not satisfy any of the required access rules.")


class IsReadOnlyRequest(BaseAppPermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return self.deny(request, view, "Only read-only access is allowed for this endpoint.")


__all__ = [
    "AllOf",
    "Capability",
    "HasCapability",
    "AnyOf",
    "BaseAppPermission",
    "HasActiveRole",
    "HasAnyRoleSlug",
    "HasDepartmentAccess",
    "HasMinimumRoleTier",
    "HasPermissionCode",
    "HasRoleOrSuperuser",
    "InRoleGroup",
    "IsAuthenticatedAndActive",
    "IsNotRequestOwner",
    "IsOwnerOrHasPermission",
    "IsReadOnlyRequest",
    "IsSuperUser",
    "MinimumTier",
    "Permission",
    "RoleRequired",
]