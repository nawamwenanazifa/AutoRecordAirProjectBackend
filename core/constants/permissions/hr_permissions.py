"""Granular permission codes for the HR module (2.D)."""
from django.db import models


class HRPermission(models.TextChoices):
    VIEW_STAFF = "hr:view_staff", "View staff"
    REGISTER_STAFF = "hr:register_staff", "Register staff"
    UPDATE_STAFF = "hr:update_staff", "Update staff"
    VIEW_STAFF_ACTIVITY_LOGS = "hr:view_activity_logs", "View staff activity logs"


__all__ = ["HRPermission"]