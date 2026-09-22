"""
core/permissions/base.py

Runtime DRF permission classes for role-based and permission-code-based
access control (spec section 4: RBAC).

Permission code constants live in core/constants/permissions/.
Role constants live in core/constants/roles/.
This file is enforcement only.

Expected user API (accounts.models.User):
    user.active_role_slugs -> Iterable[str]
    user.compiled_permissions -> Iterable[str]
"""
from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any, ClassVar

from django.core.exceptions import ImproperlyConfigured
from rest_framework.permissions import SAFE_METHODS, BasePermission

from core.constants.permissions import ALL_PERMISSIONS
from core.constants.roles.role_tiers import get_highest_tier
from core.exceptions import PermissionDenied as AppPermissionDenied

logger = logging.getLogger(__name__)

PermissionLike = str | Any


def _is_active_user(user: Any) -> bool:
    return bool(user is not None and getattr(user, "is_authenticated", False) and getattr(user, "is_active", True))


def _normalize_code(permission: PermissionLike) -> str:
    code = getattr(permission, "value", permission)
    if not isinstance(code, str) or not code.strip():
        raise ImproperlyConfigured(f"Permission code must be a non-empty string. Got {code!r}.")
    return code.strip()


def _validate_known(code: str) -> None:
    if code not in ALL_PERMISSIONS:
        raise ImproperlyConfigured(f"Unknown permission code {code!r}. Add it under core/constants/permissions/.")


def _role_slugs(user: Any) -> frozenset[str]:
    if not _is_active_user(user):
        return frozenset()
    slugs = getattr(user, "active_role_slugs", ())
    if isinstance(slugs, str):
        return frozenset({slugs})
    try:
        return frozenset(str(s) for s in slugs if s)
    except TypeError:
        return frozenset()


def _permission_codes(user: Any) -> frozenset[str]:
    if not _is_active_user(user):
        return frozenset()
    codes = getattr(user, "compiled_permissions", ())
    try:
        return frozenset(str(c) for c in codes if c)
    except TypeError:
        return frozenset()


def _log_denial(request: Any, view: Any, reason: str) -> None:
    user = getattr(request, "user", None)
    logger.warning(
        "Permission denied | user=%s | method=%s | path=%s | view=%s | reason=%s",
        getattr(user, "id", "anonymous"), getattr(request, "method", "UNKNOWN"),
        getattr(request, "path", "UNKNOWN"), view.__class__.__name__ if view else "UnknownView", reason,
    )


class BaseAppPermission(BasePermission):
    message: ClassVar[str] = "You do not have permission to perform this action."
    raise_exception: ClassVar[bool] = False

    def deny(self, request, view, reason: str | None = None, *, code: str = "PERMISSION_DENIED", extra=None) -> bool:
        denial_reason = reason or self.message
        self.message = denial_reason
        _log_denial(request, view, denial_reason)
        if self.raise_exception:
            raise AppPermissionDenied(message=denial_reason, code=code, extra=extra)
        return False


class IsAuthenticatedAndActive(BaseAppPermission):
    def has_permission(self, request, view) -> bool:
        if not _is_active_user(getattr(request, "user", None)):
            return self.deny(request, view, "Authentication required.")
        return True


class HasActiveRole(BaseAppPermission):
    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        if not _is_active_user(user):
            return self.deny(request, view, "Authentication required.")
        if not _role_slugs(user):
            return self.deny(request, view, "No active role assigned.")
        return True


class HasAnyRoleSlug(BaseAppPermission):
    required_roles: ClassVar[Sequence[str]] = ()

    def has_permission(self, request, view) -> bool:
        if not self.required_roles:
            raise ImproperlyConfigured(f"{self.__class__.__name__} must define required_roles.")
        user = getattr(request, "user", None)
        if not _is_active_user(user):
            return self.deny(request, view, "Authentication required.")
        if _role_slugs(user).intersection(self.required_roles):
            return True
        return self.deny(request, view, "Your active role does not allow this action.")


def InRoleGroup(role_group: frozenset) -> type[HasAnyRoleSlug]:
    """Factory for a permission class restricted to a named role
    group from core.constants.roles.role_groups (MANAGEMENT,
    APPROVERS, FINANCIAL_REVIEWERS, PAYMENT_EXECUTORS) rather than
    hand-listing role slugs at each call site.

    Usage (once the requisitions module exists):
        from core.constants.roles.role_groups import PAYMENT_EXECUTORS
        permission_classes = [InRoleGroup(PAYMENT_EXECUTORS)]
    """
    if not role_group:
        raise ImproperlyConfigured("Role group cannot be empty.")
    return type("InRoleGroup", (HasAnyRoleSlug,), {"required_roles": tuple(role_group)})


class HasMinimumRoleTier(BaseAppPermission):
    required_tier: ClassVar[int] = 0

    def has_permission(self, request, view) -> bool:
        user = getattr(request, "user", None)
        if not _is_active_user(user):
            return self.deny(request, view, "Authentication required.")
        role_slugs = _role_slugs(user)
        if not role_slugs:
            return self.deny(request, view, "No active role assigned.")
        if get_highest_tier(role_slugs) < self.required_tier:
            return self.deny(request, view, "Your role level does not allow this action.")
        return True


def MinimumTier(tier: int) -> type[HasMinimumRoleTier]:
    """Factory: `permission_classes = [MinimumTier(700)]`."""
    if tier < 0:
        raise ImproperlyConfigured("Minimum role tier cannot be negative.")
    return type(f"MinimumTier{tier}", (HasMinimumRoleTier,), {"required_tier": tier})


class HasPermissionCode(BaseAppPermission):
    required_permission: ClassVar[PermissionLike | None] = None

    def has_permission(self, request, view) -> bool:
        if self.required_permission is None:
            raise ImproperlyConfigured(f"{self.__class__.__name__} must define required_permission.")
        code = _normalize_code(self.required_permission)
        _validate_known(code)
        user = getattr(request, "user", None)
        if not _is_active_user(user):
            return self.deny(request, view, "Authentication required.")
        if code not in _permission_codes(user):
            return self.deny(request, view, "Your role does not grant the required permission.", extra={"required_permission": code})
        return True


def Permission(required_permission: PermissionLike) -> type[HasPermissionCode]:
    code = _normalize_code(required_permission)
    _validate_known(code)
    name = f"Permission_{code.replace(':', '_').replace('-', '_')}"
    return type(name, (HasPermissionCode,), {"required_permission": required_permission})


class IsOwnerOrHasPermission(BaseAppPermission):
    owner_field: ClassVar[str] = "created_by"
    fallback_permission: ClassVar[PermissionLike | None] = None

    def has_permission(self, request, view) -> bool:
        return _is_active_user(getattr(request, "user", None)) or self.deny(request, view, "Authentication required.")

    def has_object_permission(self, request, view, obj) -> bool:
        user = getattr(request, "user", None)
        owner = getattr(obj, self.owner_field, None)
        if owner is not None and owner == user:
            return True
        if self.fallback_permission is not None:
            code = _normalize_code(self.fallback_permission)
            _validate_known(code)
            if code in _permission_codes(user):
                return True
        return self.deny(request, view, "You can only access your own records unless your role grants broader access.")


class IsNotRequestOwner(BaseAppPermission):
    """Object-level guard for approval actions - the person who
    created the record cannot also be the one who approves/declines
    it (spec section 5.A, Requisition module: Requestor 'Cannot:
    Approve own request'). This class only BLOCKS self-approval; it
    grants nothing on its own, so combine it with a real permission
    check via AllOf, e.g.:

        permission_classes = [AllOf([Permission(RequisitionPermission.APPROVE_REQUISITION), IsNotRequestOwner])]
    """

    owner_field: ClassVar[str] = "created_by"

    def has_permission(self, request, view) -> bool:
        return _is_active_user(getattr(request, "user", None)) or self.deny(request, view, "Authentication required.")

    def has_object_permission(self, request, view, obj) -> bool:
        user = getattr(request, "user", None)
        owner = getattr(obj, self.owner_field, None)
        if owner is not None and owner == user:
            return self.deny(request, view, "You cannot approve or action your own request.", code="CANNOT_ACT_ON_OWN_REQUEST")
        return True


class HasDepartmentAccess(BaseAppPermission):
    """Object-level guard for spec section 3: 'Each department
    operates within defined permissions.' Staff can only access
    records tied to their own department, unless their role also
    holds bypass_permission (typically a *_view_reports code, giving
    cross-department visibility) or the record has no department to
    scope by at all.
    """

    department_field: ClassVar[str] = "department"
    bypass_permission: ClassVar[PermissionLike | None] = None

    def has_permission(self, request, view) -> bool:
        return _is_active_user(getattr(request, "user", None)) or self.deny(request, view, "Authentication required.")

    def has_object_permission(self, request, view, obj) -> bool:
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
    """Composite: every listed permission must pass. Accepts classes
    or instances, e.g. AllOf([Permission(...), IsNotRequestOwner])."""

    permission_classes: ClassVar[Sequence[Any]] = ()

    def has_permission(self, request, view) -> bool:
        for pc in self.permission_classes:
            perm = pc() if isinstance(pc, type) else pc
            if not perm.has_permission(request, view):
                return self.deny(request, view, str(getattr(perm, "message", self.message)))
        return True

    def has_object_permission(self, request, view, obj) -> bool:
        for pc in self.permission_classes:
            perm = pc() if isinstance(pc, type) else pc
            check = getattr(perm, "has_object_permission", None)
            if check and not check(request, view, obj):
                return self.deny(request, view, str(getattr(perm, "message", self.message)))
        return True


class AnyOf(BaseAppPermission):
    """Composite: at least one listed permission must pass."""

    permission_classes: ClassVar[Sequence[Any]] = ()

    def has_permission(self, request, view) -> bool:
        for pc in self.permission_classes:
            perm = pc() if isinstance(pc, type) else pc
            if perm.has_permission(request, view):
                return True
        return self.deny(request, view, "You do not satisfy any of the required access rules.")


class IsReadOnlyRequest(BaseAppPermission):
    def has_permission(self, request, view) -> bool:
        if request.method in SAFE_METHODS:
            return True
        return self.deny(request, view, "Only read-only access is allowed for this endpoint.")


__all__ = [
    "AllOf", "AnyOf", "BaseAppPermission", "HasActiveRole", "HasAnyRoleSlug",
    "HasDepartmentAccess", "HasMinimumRoleTier", "HasPermissionCode", "InRoleGroup",
    "IsAuthenticatedAndActive", "IsNotRequestOwner", "IsOwnerOrHasPermission",
    "IsReadOnlyRequest", "MinimumTier", "Permission",
]