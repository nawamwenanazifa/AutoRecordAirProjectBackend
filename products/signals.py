from django.db.models.signals import post_save
from django.dispatch import receiver
from products.models import Enrollment, EnrollmentStatus
from django.contrib.auth import get_user_model
import logging

try:
    from notifications.models import Notification
except ImportError:
    Notification = None

logger = logging.getLogger(__name__)
User = get_user_model()

@receiver(post_save, sender=Enrollment)
def notify_production_on_enrollment(sender, instance, created, **kwargs):
    if created and instance.status == EnrollmentStatus.RECEIVED and Notification:
        production_managers = User.objects.filter(role__name='production_manager')
        client_name = getattr(instance.client, 'display_name', str(instance.client))
        
        for manager in production_managers:
            try:
                # Using the correct fields: recipient, title, and body
                Notification.objects.create(
                    recipient=manager,
                    actor=instance.created_by if instance.created_by else None,
                    title="New Client Enrollment",
                    link=f"/enrollment/{instance.pk}",
                    message=f"Client {client_name} has been enrolled in {instance.product.name}. Please review and process."
                )
            except Exception as e:
                # Log the error but don't crash the whole enrollment request
                logger.error(f"Failed to create notification for {manager.username}: {e}")