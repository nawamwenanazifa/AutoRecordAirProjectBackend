"""One-time codes texted to a client who is creating or resetting a password."""
import uuid

from django.db import models


class ClientAccessCode(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    client = models.ForeignKey("clients.Client", related_name="access_codes", on_delete=models.CASCADE)
    # The number the code went to. Changing the client's number ends the code.
    phone_number = models.CharField(max_length=20, db_index=True)
    code_hash = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Code for {self.client_id} sent {self.created_at:%Y-%m-%d %H:%M}"
