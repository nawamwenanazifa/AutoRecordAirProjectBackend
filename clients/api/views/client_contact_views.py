from rest_framework import viewsets

from clients.api.serializers import ClientContactSerializer
from clients.models import ClientContact
from core.constants.roles.role_groups import CLIENT_DESK, CLIENT_VIEWERS
from core.permissions import RoleRequired


class ClientContactViewSet(viewsets.ModelViewSet):
    queryset = ClientContact.objects.all()
    serializer_class = ClientContactSerializer
    filterset_fields = ["client", "is_primary"]

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [RoleRequired(CLIENT_VIEWERS)()]
        return [RoleRequired(CLIENT_DESK)()]
