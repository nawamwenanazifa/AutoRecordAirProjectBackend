from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "notifications"

    def ready(self):
        from notifications.signals import requisition_status_changed
        from requisitions.services.requisition_workflow_service import register_notification_hook

        register_notification_hook(requisition_status_changed)
