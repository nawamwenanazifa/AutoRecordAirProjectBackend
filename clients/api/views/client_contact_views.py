from rest_framework import viewsets

from clients.api.serializers import ClientContactSerializer
from clients.models import ClientContact
from core.permissions import Capability


class ClientContactViewSet(viewsets.ModelViewSet):
    queryset = ClientContact.objects.all()
    serializer_class = ClientContactSerializer
    filterset_fields = ["client", "is_primary"]

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [Capability("client.view")()]
        return [Capability("client.manage")()]
