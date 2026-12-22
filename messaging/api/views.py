"""
messaging/api/views.py
======================

Internal messaging endpoints.
"""
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from rest_framework import viewsets, parsers, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.exceptions import ValidationError
from core.validators.uploads import check_upload
from messaging.models import InternalMessage, MessageAttachment
from messaging.api.serializers import InternalMessageSerializer
from notifications.services import notify_user


MAX_ATTACHMENTS = 5


def _notify_recipients(message):
    """Tell everyone the mail is for, in the app only (no email or SMS)."""
    to = Q(pk=message.recipient_id)
    if message.department_id:
        to |= Q(department_id=message.department_id)
    sender = message.sender
    users = get_user_model().objects.filter(to, is_active=True).exclude(pk=sender.pk)
    for user in users:
        notify_user(
            recipient=user, actor=sender, email=False,
            title=f"New mail from {sender.get_full_name() or sender.username}",
            message=message.subject, link=f"/messages/{message.pk}",
            entity="messaging.InternalMessage", entity_id=message.pk,
        )


class InternalMessageViewSet(viewsets.ModelViewSet):
    serializer_class = InternalMessageSerializer
    permission_classes = [IsAuthenticated]
    # Messages are never edited or hard-deleted once sent; use
    # delete_message to move one to the trash.
    http_method_names = ["get", "post", "head", "options"]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser, parsers.JSONParser]

    def get_queryset(self):
        user = self.request.user
        if self.detail:
            # One message opens for anyone it was from or to, in any folder.
            mine = Q(sender=user) | Q(recipient=user)
            if user.department_id:
                mine |= Q(department_id=user.department_id)
            return InternalMessage.objects.filter(mine)

        folder = self.request.query_params.get("folder", "inbox")
        
        if folder == "sent":
            return InternalMessage.objects.filter(sender=user, sender_deleted=False)
            
        elif folder == "trash":
            trash_filter = Q(sender=user, sender_deleted=True) | Q(
                recipient=user, recipient_deleted=True
            )
            if user.department_id:
                trash_filter |= Q(
                    department_id=user.department_id, recipient_deleted=True
                )
            return InternalMessage.objects.filter(trash_filter)
        
        # Default: Inbox
        inbox_filter = Q(recipient=user, recipient_deleted=False)
        if user.department_id:
            inbox_filter |= Q(
                department_id=user.department_id, recipient_deleted=False
            )
        return InternalMessage.objects.filter(inbox_filter).exclude(sender=user)

    def create(self, request, *args, **kwargs):
        """Custom create to handle attachments safely."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        files = request.FILES.getlist("attachments")
        if len(files) > MAX_ATTACHMENTS:
            raise ValidationError(message=f"Attach at most {MAX_ATTACHMENTS} files.", code="TOO_MANY_FILES")
        for f in files:
            check_upload(f)  # refuse before anything is saved

        # Save the message
        with transaction.atomic():
            message = serializer.save(sender=request.user)
            for f in files:
                MessageAttachment.objects.create(
                    message=message,
                    file=f,
                    filename=f.name
                )
            _notify_recipients(message)

        # Re-serialize to include the attachments in the response
        headers = self.get_success_headers(serializer.data)
        return Response(
            self.get_serializer(message).data, 
            status=status.HTTP_201_CREATED, 
            headers=headers
        )

    @action(detail=True, methods=["post"])
    def delete_message(self, request, pk=None):
        message = self.get_object()
        user = request.user
        
        if message.sender == user:
            message.sender_deleted = True
            
        if message.recipient == user or (message.department_id and message.department_id == user.department_id):
            message.recipient_deleted = True
            
        message.save()
        return Response({"status": "deleted"})
