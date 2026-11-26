from rest_framework import serializers

from clients.api.serializers.client_contact_serializers import ClientContactSerializer
from clients.models import Client


class ClientListSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)

    class Meta:
        model = Client
        fields = ["id", "client_code", "display_name", "client_type", "client_category", "status", "email", "phone_number", "created_at"]


class ClientDetailSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)
    contacts = ClientContactSerializer(many=True, read_only=True)

    class Meta:
        model = Client
        fields = [
            "id", "client_code", "display_name", "client_type",
            "client_category",
            "first_name", "last_name", "company_name", "contact_person",
            "email", "phone_number", "address", "status", "notes",
            "contacts", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "client_code", "status", "created_at", "updated_at"]

    def create(self, validated_data):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            validated_data["created_by"] = request.user
            validated_data["updated_by"] = request.user
        return super().create(validated_data)

    def update(self, instance, validated_data):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            validated_data["updated_by"] = request.user
        return super().update(instance, validated_data)


class ClientStatusActionSerializer(serializers.Serializer):
    """Body for the suspend/blacklist/reactivate actions - just a
    reason, the target status is implied by which action was called."""

    reason = serializers.CharField(required=False, allow_blank=True)
