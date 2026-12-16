"""
accounts/api/serializers/user_serializers.py
============================================

Serializers for the User model.

UserSerializer — the full read/write shape used by /users/ endpoints.
MeSerializer   — the shape returned by /auth/me/. Same as UserSerializer
                 plus two derived fields:

                     role_slugs   — list of role slugs the user holds
                     permissions  — every capability code the user has,
                                    after Settings overrides

                 Those two exist so the frontend can gate UI elements
                 without duplicating the backend's role → permission
                 mapping (which lives in core/access).
"""
from django.contrib.auth import get_user_model
from rest_framework import serializers

from accounts.api.serializers.department_serializers import DepartmentSerializer
from accounts.api.serializers.role_serializers import RoleSerializer
from accounts.models import Company, Department, Role
from accounts.services import register_staff_member, revoke_all_sessions
from core.access import user_has_capability
from core.constants.roles.protected_roles import PROTECTED_ROLES
from django.contrib.auth.password_validation import validate_password

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    role = RoleSerializer(read_only=True)
    department = DepartmentSerializer(read_only=True)

    role_id = serializers.PrimaryKeyRelatedField(
        source="role", queryset=Role.objects.all(),
        write_only=True, required=False,
    )
    department_id = serializers.PrimaryKeyRelatedField(
        source="department", queryset=Department.objects.all(),
        write_only=True, required=False, allow_null=True,
    )
    company_id = serializers.PrimaryKeyRelatedField(
        source="company", queryset=Company.objects.all(),
        write_only=True, required=False, allow_null=True,
    )
    password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = [
            "id", "username", "email", "first_name", "last_name",
            "employee_id",
            "phone_number",
            "company_id",
            "department", "department_id",
            "role", "role_id",
            "is_active", "is_active_staff",
            "date_joined", "password",
        ]
        # Account status changes only through /users/{id}/deactivate/ and
        # /reactivate/, which check staff.activate, end sessions and audit.
        read_only_fields = ["id", "date_joined", "is_active", "is_active_staff"]

    def validate_password(self, value):
        if value:
            validate_password(value)
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        actor = getattr(request, "user", None)
        role = attrs.get("role")
        if actor is not None and role is not None:
            if self.instance is not None and self.instance.pk == actor.pk and role != self.instance.role:
                raise serializers.ValidationError({"role_id": "You cannot change your own role."})
            # Director and Admin hold the keys to the system; only someone
            # who can change access rights may hand those roles out.
            if role.name in PROTECTED_ROLES and not user_has_capability(actor, "system.manage_permissions"):
                raise serializers.ValidationError(
                    {"role_id": "Only the Director or an Admin can assign this role."}
                )
        return attrs

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        instance = super().update(instance, validated_data)
        if password:
            instance.set_password(password)
            instance.save(update_fields=["password"])
            revoke_all_sessions(instance)
        return instance

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        return register_staff_member(
            actor=self.context["request"].user,
            data=validated_data,
            password=password,
        )


class PresenterOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "first_name", "last_name", "username"]


class MeSerializer(serializers.ModelSerializer):
    """The logged-in user's own profile.

    Adds two computed fields the frontend uses for RBAC:
        role_slugs   — sorted list of role slugs (usually one)
        permissions  — sorted list of granular permission codes

    Only name, email and phone can be changed here. Role, department,
    company and account status are managed by others, so a user can
    never raise their own access through this endpoint.
    """

    role = RoleSerializer(read_only=True)
    department = DepartmentSerializer(read_only=True)
    role_slugs = serializers.SerializerMethodField()
    # Capability codes this user has (core/access), after Settings overrides.
    # The frontend shows and hides actions from this list.
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "username", "email", "first_name", "last_name",
            "employee_id", "phone_number",
            "department", "role",
            "is_active", "is_active_staff",
            "date_joined", "role_slugs", "permissions",
        ]
        read_only_fields = [
            "id", "username", "employee_id", "department", "role",
            "is_active", "is_active_staff", "date_joined",
            "role_slugs", "permissions",
        ]

    def get_role_slugs(self, obj):
        return sorted(obj.active_role_slugs)

    def get_permissions(self, obj):
        return sorted(obj.compiled_permissions)
