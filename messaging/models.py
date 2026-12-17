from django.db import models
from core.files import RandomUploadPath
from core.validators.uploads import validate_document_upload
from core.models import BaseModel

class InternalMessage(BaseModel):
    sender = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="sent_messages"
    )
    department = models.ForeignKey(
        "accounts.Department", on_delete=models.SET_NULL, null=True, blank=True,
        help_text="Target department"
    )
    recipient = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, related_name="received_messages",
        null=True, blank=True, help_text="Specific user (optional)"
    )
    subject = models.CharField(max_length=255)
    body = models.TextField()
    is_read = models.BooleanField(default=False)
    
    # --- FIELDS FOR TRASH FOLDERS ---
    sender_deleted = models.BooleanField(default=False)
    recipient_deleted = models.BooleanField(default=False)
    # --------------------------------
    
    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.subject} ({self.sender})"


class MessageAttachment(BaseModel):
    message = models.ForeignKey(
        InternalMessage, on_delete=models.CASCADE, related_name="attachments"
    )
    file = models.FileField(upload_to=RandomUploadPath("internal_attachments/%Y/%m"), validators=[validate_document_upload])
    filename = models.CharField(max_length=255)

    def __str__(self):
        return self.filename