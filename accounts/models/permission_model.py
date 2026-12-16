"""
accounts/models/permission_model.py
====================================
Granular permission overrides for staff members.
"""
from django.conf import settings
from django.db import models
from core.models import BaseModel


class UserPermission(BaseModel):
    """
    Granular permission override for a specific user.
    If a user has a permission here, it overrides their role's default.
    If `granted` is True, they get the permission even if their role doesn't have it.
    If `granted` is False, they are blocked even if their role has it.
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="custom_permissions",
        on_delete=models.CASCADE
    )
    permission_code = models.CharField(
        max_length=100, db_index=True,
        help_text="e.g., 'finance.view_invoice', 'clients.create_client'"
    )
    granted = models.BooleanField(
        default=True,
        help_text="True = Grant permission, False = Revoke permission."
    )
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="permissions_granted",
        on_delete=models.SET_NULL, null=True, blank=True,
    )

    class Meta:
        unique_together = ("user", "permission_code", "is_deleted")
        ordering = ["user__username", "permission_code"]
        verbose_name = "User Permission"
        verbose_name_plural = "User Permissions"

    def __str__(self):
        action = "GRANT" if self.granted else "REVOKE"
        return f"{action} '{self.permission_code}' → {self.user}"
    

class RolePermission(models.Model):
    """A saved change to a role's default access (Settings → Role access).

    Defaults live in core/access/capabilities.py. A row here grants
    (granted=True) or removes (granted=False) one capability for every
    user with that role. Deleting the row returns the role to its default.
    """

    role = models.ForeignKey("accounts.Role", related_name="capability_overrides", on_delete=models.CASCADE)
    code = models.CharField(max_length=100, db_index=True)
    granted = models.BooleanField()
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="role_permission_changes",
        on_delete=models.SET_NULL, null=True, blank=True,
    )
    changed_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["role", "code"], name="uniq_role_permission"),
        ]
        ordering = ["role__name", "code"]
        verbose_name = "Role Permission"
        verbose_name_plural = "Role Permissions"

    def __str__(self):
        return f"{'GRANT' if self.granted else 'REVOKE'} '{self.code}' → {self.role}"
