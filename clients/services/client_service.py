"""clients/services/client_service.py - business logic for the client
status lifecycle (spec: Active/Suspended/Blacklisted), kept out of the
view so the same rule applies everywhere it's called from."""
from clients.exceptions import ClientAlreadyInTargetStatus
from clients.models import Client, ClientStatusChange


def transition_client_status(*, client: Client, new_status: str, actor, reason: str = "") -> Client:
    if client.status == new_status:
        raise ClientAlreadyInTargetStatus(extra={"status": new_status})

    previous_status = client.status
    client.status = new_status
    client.updated_by = actor
    client.save(update_fields=["status", "updated_by", "updated_at"])

    ClientStatusChange.objects.create(
        client=client, previous_status=previous_status, new_status=new_status,
        reason=reason, changed_by=actor,
    )
    return client