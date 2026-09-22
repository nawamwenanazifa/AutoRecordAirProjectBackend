"""clients/managers/client_manager.py"""
from django.db import models

from clients.querysets.client_qs import ClientQuerySet


class ClientManager(models.Manager.from_queryset(ClientQuerySet)):
    """Built from ClientQuerySet so Client.objects.by_status(...) /
    .search(...) chains work, while still excluding soft-deleted rows
    by default like every other BaseModel subclass."""

    def get_queryset(self):
        return super().get_queryset().alive()