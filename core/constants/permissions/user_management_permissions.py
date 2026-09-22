"""Granular permission codes for staff/account/role administration."""
from django.db import models


class UserManagementPermission(models.TextChoices):
    VIEW_USER = "accounts:view_user", "View user"
    CREATE_USER = "accounts:create_user", "Create user"
    UPDATE_USER = "accounts:update_user", "Update user"
    ASSIGN_ROLE = "accounts:assign_role", "Assign role"
    MANAGE_DEPARTMENTS = "accounts:manage_departments", "Manage departments"


__all__ = ["UserManagementPermission"]