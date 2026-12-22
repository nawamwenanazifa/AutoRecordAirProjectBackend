"""clients/selectors/client_activity.py - the audit trail of one client.

Gathers every audit entry about the client, from the client record itself to
its contacts, orders, airtime, invoices, payments, refunds and purchase
orders.

Client changes were not written to the audit trail at first. For those older
events the entry is rebuilt, read-only, from what the client record and its
status history already hold. The audit trail itself is never back-filled: it
only contains what was recorded at the time."""
from django.db.models import Q

from clients.models import Client, ClientContact, ClientStatusChange
from clients.services.client_service import CLIENT_ENTITY, CONTACT_ENTITY, STATUS_ACTIONS
from core.models import AuditLog


def _related_records(client: Client) -> dict:
    """Audit entity name -> the records of that kind that belong to the client."""
    from finance.models import Invoice, Payment
    from finance.models.purchase_order_model import PurchaseOrder
    from finance.models.refund_model import Refund
    from products.models import Enrollment
    from programs.models import AirtimeSlot

    # all_objects: a deleted record keeps its history.
    return {
        CONTACT_ENTITY: ClientContact.all_objects.filter(client=client),
        "products.Enrollment": Enrollment.all_objects.filter(client=client),
        "programs.AirtimeSlot": AirtimeSlot.all_objects.filter(client=client),
        "finance.Invoice": Invoice.all_objects.filter(client=client),
        "finance.Payment": Payment.all_objects.filter(invoice__client=client),
        "finance.Refund": Refund.all_objects.filter(payment__invoice__client=client),
        "finance.PurchaseOrder": PurchaseOrder.all_objects.filter(client=client),
    }


def _rebuilt_entry(*, source, actor, action, client, extra) -> AuditLog:
    """An unsaved entry standing in for one that was never recorded."""
    return AuditLog(
        id=source.pk, created_at=source.created_at, actor=actor,
        actor_repr=str(actor) if actor else "", action=action,
        entity=CLIENT_ENTITY, entity_id=str(client.pk), extra=extra,
    )


def client_activity(client: Client) -> list[AuditLog]:
    """Every audit entry about ``client``, newest first."""
    match = Q(entity=CLIENT_ENTITY, entity_id=str(client.pk))
    for entity, records in _related_records(client).items():
        if ids := [str(pk) for pk in records.values_list("pk", flat=True)]:
            match |= Q(entity=entity, entity_id__in=ids)
    entries = list(AuditLog.objects.filter(match))

    own = [e for e in entries if e.entity == CLIENT_ENTITY]
    recorded_changes = {e.extra.get("status_change_id") for e in own}
    rebuilt = [
        _rebuilt_entry(
            source=change, actor=change.changed_by, action=STATUS_ACTIONS[change.new_status], client=client,
            extra={"previous_status": change.previous_status, "new_status": change.new_status, "reason": change.reason},
        )
        for change in ClientStatusChange.objects.filter(client=client).select_related("changed_by")
        if str(change.pk) not in recorded_changes
    ]
    if not any(e.action == "client.registered" for e in own):
        rebuilt.append(_rebuilt_entry(
            source=client, actor=client.created_by, action="client.registered", client=client,
            extra={"client": client.display_name, "client_code": client.client_code},
        ))
    return sorted(entries + rebuilt, key=lambda e: e.created_at, reverse=True)
