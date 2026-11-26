from django.db.models.signals import post_save
from django.dispatch import receiver
from requisitions.models import Requisition
from accounts.models import User
from notifications.models import Notification

def notify_role(role_name, title, message, link):
    users = User.objects.filter(role__name=role_name)
    for user in users:
        Notification.objects.create(
            recipient=user,
            title=title,
            message=message,
            link=link
        )

@receiver(post_save, sender=Requisition)
def requisition_status_changed(sender, instance, created, **kwargs):
    if created:
        return

    # We only notify on specific status transitions
    status = instance.status
    link = f"/requisitions/{instance.id}"
    ref = instance.requisition_number

    if status == "submitted":
        notify_role("finance", "New Requisition", f"Requisition {ref} was submitted.", link)
    elif status == "sent_to_station_manager":
        notify_role("station_manager", "Requisition Needs Approval", f"Requisition {ref} awaits your approval.", link)
    elif status == "sent_to_director":
        notify_role("director", "Requisition Needs Authorization", f"Requisition {ref} awaits your authorization.", link)
    elif status == "authorized":
        notify_role("accountant", "Payment Authorized", f"Requisition {ref} is authorized. Please process payment.", link)
    elif status == "payment_processed":
        # Notify the specific requester
        Notification.objects.create(
            recipient=instance.requester,
            title="Requisition Paid",
            message=f"Your requisition {ref} has been processed and paid.",
            link=link
        )