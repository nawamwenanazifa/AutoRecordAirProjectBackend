"""
accounts/api/views/permission_views.py
======================================
Settings → access rights. The backend is the single source: the list of
capabilities and their role defaults live in core/access/capabilities.py,
and the overrides saved here are what every API permission check reads.

    GET  /permissions/catalog/            every capability, grouped by module
    GET  /permissions/roles/              role × capability matrix (effective)
    POST /permissions/roles/toggle/       {role, code, granted: true|false|null}
    GET  /permissions/user/{id}/          one user's effective access, with source
    POST /permissions/toggle/             {user_id, permission_code, granted: true|false|null}
    GET  /permissions/                    every saved user override

``granted: null`` removes the override, so the role default applies again.
Reading the catalog is open to any signed-in user; the rest needs
``system.manage_permissions`` (Director and Admin by default).
"""
from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import Role, RolePermission, UserPermission
from core.access import (
    CAPABILITIES,
    bump_access_version,
    effective_capabilities,
    get_capability,
    role_capabilities,
)
from core.access.capabilities import LOCKED_ROLE_GRANTS
from core.constants.roles import CLIENT
from core.constants.roles.display_names import ROLE_DISPLAY_NAMES
from core.permissions import Capability
from core.services.audit import record_audit_log


def _parse_granted(value):
    """True / False, or None for 'remove the override'."""
    if value is None:
        return None
    if isinstance(value, str):
        v = value.strip().lower()
        if v in {"", "null", "none", "inherit", "default"}:
            return None
        return v in {"1", "true", "yes", "on"}
    return bool(value)


def _role_row(role):
    display = ROLE_DISPLAY_NAMES.get(role.name) or role.name.replace("_", " ").title()
    return {"id": role.pk, "name": role.name, "display_name": str(display)}


class UserPermissionViewSet(viewsets.ViewSet):

    def get_permissions(self):
        if self.action == "catalog":
            return [IsAuthenticated()]
        return [Capability("system.manage_permissions")()]

    # --- catalog ------------------------------------------------------------
    @action(detail=False, methods=["get"])
    def catalog(self, request):
        """GET /permissions/catalog/ — every capability the API checks."""
        return Response([c.as_dict() for c in CAPABILITIES])

    # --- role level ---------------------------------------------------------
    @action(detail=False, methods=["get"])
    def roles(self, request):
        """GET /permissions/roles/ — what each role can do, and whether that
        is the default or a saved change."""
        roles = list(Role.objects.exclude(name=CLIENT).order_by("name"))
        overrides = dict(
            ((name, code), granted)
            for name, code, granted in RolePermission.objects.values_list("role__name", "code", "granted")
        )
        matrix = {}
        for role in roles:
            caps = role_capabilities(role.name, overrides)
            matrix[role.name] = {
                code: {
                    "granted": granted,
                    "source": source,
                    "default": role.name in get_capability(code).default_roles,
                    "locked": role.name in LOCKED_ROLE_GRANTS.get(code, ()),
                }
                for code, (granted, source) in caps.items()
            }
        return Response({
            "roles": [_role_row(r) for r in roles],
            "capabilities": [c.as_dict() for c in CAPABILITIES],
            "matrix": matrix,
        })

    @action(detail=False, methods=["post"], url_path="roles/toggle")
    def role_toggle(self, request):
        """POST /permissions/roles/toggle/ {role: id or name, code, granted}."""
        code = request.data.get("code") or request.data.get("permission_code")
        cap = get_capability(code)
        if cap is None:
            return Response({"error": "Unknown permission."}, status=400)
        role_key = request.data.get("role") or request.data.get("role_id")
        role = (
            Role.objects.filter(pk=role_key).first()
            if str(role_key).isdigit()
            else Role.objects.filter(name=role_key).first()
        )
        if role is None:
            return Response({"error": "Role not found."}, status=404)
        granted = _parse_granted(request.data.get("granted"))
        if granted is False and role.name in LOCKED_ROLE_GRANTS.get(code, ()):
            return Response(
                {"error": "This would lock everyone out of Settings, so it can't be removed from this role.",
                 "code": "PERMISSION_LOCKED"},
                status=409,
            )

        with transaction.atomic():
            # Saving the default value is the same as having no override.
            if granted is None or granted == (role.name in cap.default_roles):
                RolePermission.objects.filter(role=role, code=code).delete()
                source = "default"
                granted = role.name in cap.default_roles
            else:
                RolePermission.objects.update_or_create(
                    role=role, code=code, defaults={"granted": granted, "changed_by": request.user},
                )
                source = "role"
            record_audit_log(
                actor=request.user,
                action="role_permission.granted" if granted else "role_permission.revoked",
                entity="accounts.Role",
                entity_id=role.pk,
                extra={"role": role.name, "permission_code": code, "source": source},
            )
        bump_access_version()
        return Response({"role": role.name, "code": code, "granted": granted, "source": source})

    # --- user level ---------------------------------------------------------
    def list(self, request):
        """GET /permissions/ — every saved user override."""
        perms = UserPermission.objects.filter(is_deleted=False).select_related("user")
        return Response([{
            "id": p.id,
            "user_id": p.user_id,
            "username": p.user.username,
            "permission_code": p.permission_code,
            "granted": p.granted,
        } for p in perms])

    @action(detail=False, methods=["get"], url_path=r"user/(?P<user_id>[^/.]+)")
    def user_permissions(self, request, user_id=None):
        """GET /permissions/user/{id}/ — effective access for one user.

        Each row: code, granted (what the API will do), role_granted (what
        their role gives), override (true/false, or null when none).
        """
        target = get_user_model().objects.select_related("role").filter(pk=user_id).first()
        if target is None:
            return Response({"error": "User not found."}, status=404)
        role_name = target.role.name if target.role_id else None
        role_caps = role_capabilities(role_name) if role_name else {}
        overrides = dict(
            UserPermission.objects.filter(user=target, is_deleted=False).values_list("permission_code", "granted")
        )
        effective = effective_capabilities(target)
        rows = []
        for cap in CAPABILITIES:
            role_granted = bool(role_caps.get(cap.code, (False, None))[0])
            rows.append({
                "code": cap.code,
                "permission_code": cap.code,
                "module": cap.module,
                "label": cap.label,
                "role_granted": role_granted,
                "override": overrides.get(cap.code),
                "granted": cap.code in effective,
            })
        return Response({
            "user": {
                "id": target.pk,
                "username": target.username,
                "full_name": target.get_full_name(),
                "role": role_name,
                "is_superuser": target.is_superuser,
            },
            "capabilities": rows,
        })

    @action(detail=False, methods=["post"])
    def toggle(self, request):
        """POST /permissions/toggle/ {user_id, permission_code, granted}."""
        code = request.data.get("permission_code") or request.data.get("code")
        if get_capability(code) is None:
            return Response({"error": "Unknown permission."}, status=400)
        target = get_user_model().objects.filter(pk=request.data.get("user_id")).first()
        if target is None:
            return Response({"error": "User not found."}, status=404)
        if target.pk == request.user.pk:
            return Response({"error": "You cannot change your own permissions."}, status=403)
        granted = _parse_granted(request.data.get("granted", True))

        with transaction.atomic():
            UserPermission.objects.filter(user=target, permission_code=code, is_deleted=False).delete()
            if granted is not None:
                UserPermission.objects.create(
                    user=target, permission_code=code, granted=granted, granted_by=request.user,
                )
            record_audit_log(
                actor=request.user,
                action={True: "user_permission.granted", False: "user_permission.revoked",
                        None: "user_permission.reset"}[granted],
                entity="accounts.User",
                entity_id=target.pk,
                extra={"permission_code": code},
            )
        bump_access_version()
        return Response({
            "user_id": target.pk,
            "permission_code": code,
            "override": granted,
            "granted": code in effective_capabilities(target),
        })
