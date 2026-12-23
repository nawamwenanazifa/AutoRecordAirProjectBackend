"""clients/managers/client_manager.py"""
from django.db import models

from clients.querysets.client_qs import ClientQuerySet


class ClientManager(models.Manager.from_queryset(ClientQuerySet)):
    """Built from ClientQuerySet so Client.objects.by_status(...) /
    .search(...) chains work, while still excluding soft-deleted rows
    by default like every other BaseModel subclass.

    The station's own record is left out too, so it can't be listed as a
    client, ordered for or invoiced. Reach it with ``station()``."""

    def get_queryset(self):
        return super().get_queryset().alive().filter(is_station=False)

    def station(self):
        """The record the station's own programs are scheduled under."""
        return self.model.all_objects.get_or_create(is_station=True, defaults={
            "client_code": "STATION", "client_type": "company", "company_name": "The station",
        })[0]
