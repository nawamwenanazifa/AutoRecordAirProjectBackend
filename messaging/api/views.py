"""
messaging/api/views.py
======================

Internal messaging endpoints.
"""
from django.db.models import Q
from rest_framework import viewsets, parsers, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from core.exceptions import ValidationError
from core.validators.uploads import check_upload
from messaging.models import InternalMessage, MessageAttachment
from messaging.api.serializers import InternalMessageSerializer


MAX_ATTACHMENTS = 5


class InternalMessageViewSet(viewsets.ModelViewSet):
    serializer_class = InternalMessageSerializer
    permission_classes = [IsAuthenticated]
    # Messages are never edited or hard-deleted once sent; use
    # delete_message to move one to the trash.
    http_method_names = ["get", "post", "head", "options"]
    parser_classes = [parsers.MultiPartParser, parsers.FormParser, parsers.JSONParser]

    def get_queryset(self):
        user = self.request.user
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
        message = serializer.save(sender=request.user)
        
        for f in files:
            MessageAttachment.objects.create(
                message=message,
                file=f,
                filename=f.name
            )
            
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
