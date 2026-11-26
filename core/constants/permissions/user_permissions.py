"""
core/constants/permissions/user_permissions.py
==============================================

Permission codes for the User application — the facade for
individual (natural-person) clients.

Distinct from ``clients_permissions.py`` (plural) — that file's codes
gate the underlying business module. These gate the User facade.
A role might hold ``clients.view_client`` (can see all client rows)
but NOT ``user.view`` (can't see the individual-client view).
"""
from django.db import models


class UserPermission(models.TextChoices):
    VIEW_CLIENT = "user.view", "View individual client"
    CREATE_CLIENT = "user.create", "Register a new individual client"
    UPDATE_CLIENT = "user.update", "Update individual client details"
    SUSPEND_CLIENT = "user.suspend", "Suspend an individual client"
    BLACKLIST_CLIENT = "user.blacklist", "Blacklist an individual client"
    REACTIVATE_CLIENT = "user.reactivate", "Reactivate a suspended individual client"
    VIEW_CLIENT_REPORTS = "user.view_reports", "View individual-client reports"


__all__ = ["UserPermission"]