from rest_framework import permissions, viewsets

from clients.api.serializers import ClientContactSerializer
from clients.models import ClientContact


class ClientContactViewSet(viewsets.ModelViewSet):
    queryset = ClientContact.objects.all()
    serializer_class = ClientContactSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["client", "is_primary"]