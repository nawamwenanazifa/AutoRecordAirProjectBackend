"""clients/services/client_service.py - business logic for clients: the
status lifecycle (spec: Active/Suspended/Blacklisted) and the audit trail
(spec section 11). Kept out of the views so the same rules apply everywhere.

Every change here is transactional: the change and its audit row are saved
together or not at all."""
from django.db import transaction

from clients.constants import ClientStatus
from clients.exceptions import ClientAlreadyInTargetStatus
from clients.models import Client, ClientContact, ClientStatusChange
from core.services.audit import record_audit_log

CLIENT_ENTITY = "clients.Client"
CONTACT_ENTITY = "clients.ClientContact"

STATUS_ACTIONS = {
    ClientStatus.ACTIVE: "client.reactivated",
    ClientStatus.SUSPENDED: "client.suspended",
    ClientStatus.BLACKLISTED: "client.blacklisted",
}

# Audit rows can never be erased, so for contact details and notes only the
# name of the changed field is kept, not the old and new values.
FIELDS_WITH_VALUES = {"client_type", "client_category", "company_name", "first_name", "last_name", "is_primary"}


def _describe_client(client: Client) -> dict:
    return {"client": client.display_name, "client_code": client.client_code}


def _describe_contact(contact: ClientContact) -> dict:
    return {**_describe_client(contact.client), "client_id": contact.client_id, "contact": contact.name}


def snapshot(instance, fields) -> dict:
    """The current values of ``fields``, to compare against after a save."""
    return {field: getattr(instance, field) for field in fields}


def _changes(instance, before: dict) -> dict:
    changed = {f: (old, getattr(instance, f)) for f, old in before.items() if getattr(instance, f) != old}
    if not changed:
        return {}
    extra = {"changed_fields": sorted(changed)}
    values = {f: f"{old or '-'} -> {new or '-'}" for f, (old, new) in changed.items() if f in FIELDS_WITH_VALUES}
    if values:
        extra["changes"] = values
    return extra


def audit_client_registered(*, client: Client, actor) -> None:
    record_audit_log(
        actor=actor, action="client.registered", entity=CLIENT_ENTITY, entity_id=client.pk,
        extra={**_describe_client(client), "client_type": client.client_type, "client_category": client.client_category},
    )


def audit_client_updated(*, client: Client, before: dict, actor) -> None:
    """Records which fields changed. Saving without a change records nothing."""
    if changes := _changes(client, before):
        record_audit_log(
            actor=actor, action="client.updated", entity=CLIENT_ENTITY, entity_id=client.pk,
            extra={**_describe_client(client), **changes},
        )


@transaction.atomic
def delete_client(*, client: Client, actor) -> None:
    client.delete(user=actor)  # soft delete
    record_audit_log(
        actor=actor, action="client.deleted", entity=CLIENT_ENTITY, entity_id=client.pk,
        extra=_describe_client(client),
    )


def audit_contact_added(*, contact: ClientContact, actor) -> None:
    record_audit_log(
        actor=actor, action="client.contact_added", entity=CONTACT_ENTITY, entity_id=contact.pk,
        extra=_describe_contact(contact),
    )


def audit_contact_updated(*, contact: ClientContact, before: dict, actor) -> None:
    if changes := _changes(contact, before):
        record_audit_log(
            actor=actor, action="client.contact_updated", entity=CONTACT_ENTITY, entity_id=contact.pk,
            extra={**_describe_contact(contact), **changes},
        )


@transaction.atomic
def delete_contact(*, contact: ClientContact, actor) -> None:
    contact.delete(user=actor)  # soft delete
    record_audit_log(
        actor=actor, action="client.contact_removed", entity=CONTACT_ENTITY, entity_id=contact.pk,
        extra=_describe_contact(contact),
    )


@transaction.atomic
def transition_client_status(*, client: Client, new_status: str, actor, reason: str = "") -> Client:
    if client.status == new_status:
        raise ClientAlreadyInTargetStatus(extra={"status": new_status})

    previous_status = client.status
    client.status = new_status
    client.updated_by = actor
    client.save(update_fields=["status", "updated_by", "updated_at"])

    change = ClientStatusChange.objects.create(
        client=client, previous_status=previous_status, new_status=new_status,
        reason=reason, changed_by=actor,
    )
    record_audit_log(
        actor=actor, action=STATUS_ACTIONS[new_status], entity=CLIENT_ENTITY, entity_id=client.pk,
        extra={
            **_describe_client(client), "previous_status": previous_status, "new_status": new_status,
            "reason": reason, "status_change_id": change.pk,
        },
    )
    return client
