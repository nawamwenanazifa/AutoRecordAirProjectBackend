from django.db import transaction
from rest_framework import viewsets

from clients.api.serializers import ClientContactSerializer
from clients.models import ClientContact
from clients.services.client_service import (
    audit_contact_added,
    audit_contact_updated,
    delete_contact,
    snapshot,
)
from core.permissions import Capability


class ClientContactViewSet(viewsets.ModelViewSet):
    queryset = ClientContact.objects.all()
    serializer_class = ClientContactSerializer
    filterset_fields = ["client", "is_primary"]

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [Capability("client.view")()]
        return [Capability("client.manage")()]

    @transaction.atomic
    def perform_create(self, serializer):
        user = self.request.user
        audit_contact_added(contact=serializer.save(created_by=user, updated_by=user), actor=user)

    @transaction.atomic
    def perform_update(self, serializer):
        user = self.request.user
        before = snapshot(serializer.instance, serializer.validated_data)
        audit_contact_updated(contact=serializer.save(updated_by=user), before=before, actor=user)

    def perform_destroy(self, instance):
        delete_contact(contact=instance, actor=self.request.user)
