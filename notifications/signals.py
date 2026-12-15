"""
notifications/signals.py
========================
Requisition workflow notifications (Requisition spec §7).

Installed as the workflow's notification hook at NotificationsConfig.ready(),
so it fires exactly once per status change (the old post_save signal
fired on every save of the row, which sent duplicates).

    submitted                   → Finance
    sent to Station Manager     → Station Manager
    declined (SM or Director)   → Finance and the requester
    approved by Station Manager → Finance (to send to the Director)
    sent to Director            → Director
    authorized                  → Accountant
    payment processed           → requester
    closed                      → requester
"""
from core.constants.roles.roles import (
    ACCOUNTANT,
    DIRECTOR,
    FINANCE,
    FINANCE_MANAGER,
    STATION_MANAGER,
)
from notifications.constants import NotificationCategory, NotificationPriority
from notifications.services import notify_role, notify_user
from requisitions.constants import RequisitionStatus

_FINANCE = (FINANCE, FINANCE_MANAGER)


def requisition_status_changed(*, requisition, previous_status, new_status, actor, extra):
    ref = requisition.requisition_number
    link = f"/requisitions/{requisition.pk}"
    common = dict(
        link=link,
        actor=actor,
        entity="requisitions.Requisition",
        entity_id=requisition.pk,
        extra={"previous_status": previous_status, "new_status": new_status},
    )
    amount = f"{requisition.currency} {requisition.amount_requested:,.0f}"

    if new_status == RequisitionStatus.SUBMITTED:
        notify_role(_FINANCE, exclude=actor, category=NotificationCategory.REQUISITION_SUBMITTED,
                    title="New requisition", message=f"Requisition {ref} ({amount}) was submitted for review.", **common)
    elif new_status == RequisitionStatus.SENT_TO_STATION_MANAGER:
        notify_role(STATION_MANAGER, exclude=actor, category=NotificationCategory.REQUISITION_FORWARDED,
                    title="Requisition needs your approval",
                    message=f"Requisition {ref} ({amount}) awaits your approval.", **common)
    elif new_status in (RequisitionStatus.DECLINED_BY_STATION_MANAGER, RequisitionStatus.DECLINED_BY_DIRECTOR):
        who = "Station Manager" if new_status == RequisitionStatus.DECLINED_BY_STATION_MANAGER else "Director"
        notify_role(_FINANCE, exclude=actor, category=NotificationCategory.REQUISITION_DECLINED,
                    priority=NotificationPriority.HIGH, title=f"Requisition declined by {who}",
                    message=f"Requisition {ref} was declined and returned to Finance.", **common)
        notify_user(recipient=requisition.requester, category=NotificationCategory.REQUISITION_DECLINED,
                    title=f"Your requisition was declined by the {who}",
                    message=f"Requisition {ref} was declined. Finance will follow up.", **common)
    elif new_status == RequisitionStatus.APPROVED_BY_STATION_MANAGER:
        notify_role(_FINANCE, exclude=actor, category=NotificationCategory.REQUISITION_APPROVED,
                    title="Requisition approved by Station Manager",
                    message=f"Requisition {ref} is approved. Send it to the Director.", **common)
    elif new_status == RequisitionStatus.SENT_TO_DIRECTOR:
        notify_role(DIRECTOR, exclude=actor, category=NotificationCategory.REQUISITION_FORWARDED,
                    title="Requisition needs your authorization",
                    message=f"Requisition {ref} ({amount}) awaits your authorization.", **common)
    elif new_status == RequisitionStatus.AUTHORIZED:
        notify_role(ACCOUNTANT, exclude=actor, category=NotificationCategory.REQUISITION_AUTHORIZED,
                    priority=NotificationPriority.HIGH, title="Payment authorized",
                    message=f"Requisition {ref} ({amount}) is authorized. Please process payment.", **common)
    elif new_status == RequisitionStatus.PAYMENT_PROCESSED:
        notify_user(recipient=requisition.requester, category=NotificationCategory.REQUISITION_PAYMENT,
                    title="Your requisition has been paid",
                    message=f"Requisition {ref} has been paid (ref {requisition.payment_reference or '-'}).",
                    **common)
    elif new_status == RequisitionStatus.CLOSED:
        notify_user(recipient=requisition.requester, category=NotificationCategory.REQUISITION_CLOSED,
                    title="Requisition closed", message=f"Requisition {ref} is closed.", email=False, **common)
