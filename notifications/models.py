from django.db import models
from core.models import BaseModel


class Notification(BaseModel):
    recipient = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="notifications"
    )
    title = models.CharField(max_length=255)
    message = models.TextField(blank=True, default="")
    link = models.CharField(max_length=255, blank=True, default="")
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        db_table = "notifications_notification"

    def __str__(self):
        return f"{self.title} - {self.recipient}"