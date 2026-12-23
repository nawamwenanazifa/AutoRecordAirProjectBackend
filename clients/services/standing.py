"""New business is only for clients in good standing (spec §2.A client status)."""
from rest_framework import serializers

from clients.constants import ClientStatus


def check_client_can_buy(client):
    """For a serializer: refuse a suspended or blacklisted client."""
    if client.status != ClientStatus.ACTIVE:
        raise serializers.ValidationError(
            f"{client.display_name} is {client.get_status_display().lower()}. "
            "Reactivate the client before taking a new order or invoice."
        )
    return client


__all__ = ["check_client_can_buy"]
