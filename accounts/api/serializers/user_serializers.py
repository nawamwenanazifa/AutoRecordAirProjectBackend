from django.contrib.auth import get_user_model
from rest_framework import serializers

from accounts.api.serializers.department_serializers import DepartmentSerializer
from accounts.api.serializers.role_serializers import RoleSerializer
from accounts.models import Department, Role
from accounts.services import register_staff_member

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    role = RoleSerializer(read_only=True)
    department = DepartmentSerializer(read_only=True)
    role_id = serializers.PrimaryKeyRelatedField(source="role", queryset=Role.objects.all(), write_only=True, required=False)
    department_id = serializers.PrimaryKeyRelatedField(source="department", queryset=Department.objects.all(), write_only=True, required=False)
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = [
            "id", "username", "email", "first_name", "last_name", "employee_id",
            "phone_number", "department", "department_id", "role", "role_id",
            "is_active", "is_active_staff", "date_joined", "password",
        ]
        read_only_fields = ["id", "date_joined"]

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        return register_staff_member(actor=self.context["request"].user, data=validated_data, password=password)


class MeSerializer(UserSerializer):
    class Meta(UserSerializer.Meta):
        read_only_fields = UserSerializer.Meta.read_only_fields + ["role", "department"]