"""Granular permission codes for the Client Management module (2.A)."""
from django.db import models


class ClientPermission(models.TextChoices):
    VIEW_CLIENT = "clients:view_client", "View client"
    CREATE_CLIENT = "clients:create_client", "Create client"
    UPDATE_CLIENT = "clients:update_client", "Update client"
    DELETE_CLIENT = "clients:delete_client", "Delete client"
    CHANGE_CLIENT_STATUS = "clients:change_status", "Suspend / blacklist / reactivate client"
    VIEW_CLIENT_REPORTS = "clients:view_reports", "View client reports"


__all__ = ["ClientPermission"]