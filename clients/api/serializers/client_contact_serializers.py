from rest_framework import serializers

from clients.models import ClientContact


class ClientContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClientContact
        fields = ["id", "client", "name", "title", "phone_number", "email", "is_primary"]
        read_only_fields = ["id"]