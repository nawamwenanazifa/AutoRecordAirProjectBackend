"""accounts/models/role_model.py - spec section 4, RBAC. Carries the
coarse permission flags every module's ViewSets check via
core.permissions.HasPermissionCode (expanded to granular codes by
accounts' own compile_permissions_for_role, built later), plus the
`name` slug used for named-role checks (core.permissions.HasAnyRoleSlug)."""
from django.db import models

from core.constants.roles.display_names import ROLE_DISPLAY_NAMES
from core.constants.roles.roles import ALL_ROLES, CLIENT


class Role(models.Model):
    name = models.CharField(
        max_length=30,
        choices=[(slug, ROLE_DISPLAY_NAMES.get(slug, slug)) for slug in sorted(ALL_ROLES | {CLIENT})],
        unique=True,
    )
    can_view = models.BooleanField(default=True)
    can_create = models.BooleanField(default=False)
    can_update = models.BooleanField(default=False)
    can_approve = models.BooleanField(default=False)
    can_delete = models.BooleanField(default=False)
    can_report = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return ROLE_DISPLAY_NAMES.get(self.name, self.name)