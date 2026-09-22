from rest_framework import serializers

from accounts.models import Role


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Role
        fields = ["id", "name", "can_view", "can_create", "can_update", "can_approve", "can_delete", "can_report"]