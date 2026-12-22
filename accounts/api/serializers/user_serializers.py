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

from core.validators.contacts import normalize_email, validate_email_address

from accounts.api.serializers.department_serializers import DepartmentSerializer
from accounts.api.serializers.role_serializers import RoleSerializer
from accounts.models import Company, Department, Role
from accounts.services import register_staff_member
from hr.models import EmployeeType
from core.access import user_has_capability
from core.constants.roles import ADMIN, CLIENT
from core.constants.roles.protected_roles import PROTECTED_ROLES

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """An employee. Registering one never creates a login: username,
    password and system access are set through /users/{id}/grant-access/
    (staff.grant_access). ``login_username`` is the sign-in name, or null
    for an employee without system access."""

    role = RoleSerializer(read_only=True)
    department = DepartmentSerializer(read_only=True)

    role_id = serializers.PrimaryKeyRelatedField(
        source="role", queryset=Role.objects.exclude(name=CLIENT),
        write_only=True, required=False, allow_null=True,
    )
    department_id = serializers.PrimaryKeyRelatedField(
        source="department", queryset=Department.objects.all(),
        write_only=True, required=False, allow_null=True,
    )
    company_id = serializers.PrimaryKeyRelatedField(
        source="company", queryset=Company.objects.all(),
        write_only=True, required=False, allow_null=True,
    )
    email = serializers.EmailField(
        required=False, allow_null=True, allow_blank=True, validators=[validate_email_address],
    )
    employee_type_id = serializers.PrimaryKeyRelatedField(
        source="employee_type", queryset=EmployeeType.objects.all(),
        write_only=True, required=False, allow_null=True,
    )
    employee_type_name = serializers.CharField(source="employee_type.name", read_only=True, default=None)
    login_username = serializers.SerializerMethodField()
    access_granted_by_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "username", "login_username", "email", "first_name", "last_name",
            "employee_id",
            "phone_number",
            "employee_type", "employee_type_id", "employee_type_name",
            "job_title", "nationality",
            "company_id",
            "department", "department_id",
            "role", "role_id",
            "is_active", "is_active_staff",
            "has_system_access", "access_granted_at", "access_granted_by_name",
            "date_joined",
        ]
        # Employment status changes only through /deactivate/ and /reactivate/
        # (staff.activate); sign-in only through /grant-access/,
        # /revoke-access/ and /set-password/ (staff.grant_access).
        read_only_fields = [
            "id", "username", "date_joined", "is_active", "is_active_staff", "employee_type",
            "has_system_access", "access_granted_at",
        ]

    def get_login_username(self, obj):
        return obj.username if obj.has_system_access else None

    def get_access_granted_by_name(self, obj):
        by = obj.access_granted_by
        return (by.get_full_name() or by.username) if by else None

    def validate_email(self, value):
        value = normalize_email(value) or None
        if value:
            others = User.objects.filter(email__iexact=value)
            if self.instance is not None:
                others = others.exclude(pk=self.instance.pk)
            if others.exists():
                raise serializers.ValidationError("Another staff member already uses this email address.")
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        actor = getattr(request, "user", None)
        if actor is not None and self.instance is not None:
            # A password reset link goes to the email address, so changing an
            # administrator's email is as good as changing their password.
            current_role = getattr(self.instance.role, "name", None)
            touches_login = (
                ("email" in attrs and (attrs["email"] or None) != (self.instance.email or None))
                or ("role" in attrs and attrs["role"] != self.instance.role)
            )
            if (
                touches_login
                and self.instance.has_system_access
                and (self.instance.is_superuser or current_role in PROTECTED_ROLES)
                and not user_has_capability(actor, "system.manage_permissions")
            ):
                raise serializers.ValidationError(
                    "Only the Director or an Admin can change the email or role of this account."
                )
        if actor is not None and "role" in attrs:
            role = attrs["role"]
            current = getattr(self.instance, "role", None)
            if self.instance is not None and role != current:
                if self.instance.pk == actor.pk:
                    raise serializers.ValidationError({"role_id": "You cannot change your own role."})
                # A system user's role decides what they can do, so changing
                # it is an access decision, not an HR edit.
                if self.instance.has_system_access and not user_has_capability(actor, "staff.grant_access"):
                    raise serializers.ValidationError(
                        {"role_id": "Changing a system user's role needs the right to grant system access."}
                    )
            # Director and Admin hold the keys to the system; only someone
            # who can change access rights may hand those roles out.
            if role is not None and role.name in PROTECTED_ROLES and not user_has_capability(
                actor, "system.manage_permissions"
            ):
                raise serializers.ValidationError(
                    {"role_id": "Only the Director or an Admin can assign this role."}
                )
        return attrs

    def create(self, validated_data):
        return register_staff_member(
            actor=self.context["request"].user,
            data=validated_data,
        )


class SystemUserSerializer(UserSerializer):
    """A person who can sign in, as shown on the System users page."""

    role_display = serializers.SerializerMethodField()
    is_administrator = serializers.SerializerMethodField()
    two_factor_enabled = serializers.SerializerMethodField()

    class Meta(UserSerializer.Meta):
        fields = UserSerializer.Meta.fields + [
            "role_display", "is_administrator", "is_superuser", "last_login", "two_factor_enabled",
        ]
        read_only_fields = UserSerializer.Meta.read_only_fields + ["is_superuser", "last_login"]

    def get_role_display(self, obj):
        return str(obj.role) if obj.role_id else None

    def get_is_administrator(self, obj):
        return obj.is_superuser or ADMIN in obj.active_role_slugs

    def get_two_factor_enabled(self, obj):
        # Reverse one-to-one: read through select_related, one query for the list.
        device = getattr(obj, "two_factor_device", None)
        return bool(device and device.confirmed_at)


class GrantAccessSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    role_id = serializers.PrimaryKeyRelatedField(queryset=Role.objects.exclude(name=CLIENT))
    # Optional personal rights on top of the role: {"finance.view": true, ...}
    permissions = serializers.DictField(child=serializers.BooleanField(allow_null=True), required=False)


class PasswordSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)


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
    # Two-step sign-in: is it on, and must this user have it. When
    # required and not on, the app shows only the set-up screen.
    two_factor_enabled = serializers.SerializerMethodField()
    two_factor_required = serializers.SerializerMethodField()
    # On a client's own login: the client it belongs to. Null for staff.
    client = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "username", "email", "first_name", "last_name",
            "employee_id", "phone_number",
            "department", "role",
            "is_active", "is_active_staff", "has_system_access",
            "date_joined", "role_slugs", "permissions",
            "two_factor_enabled", "two_factor_required", "client",
        ]
        read_only_fields = [
            "id", "username", "employee_id", "department", "role",
            "is_active", "is_active_staff", "has_system_access", "date_joined",
            "role_slugs", "permissions",
        ]

    def get_client(self, obj):
        from clients.selectors.portal import portal_client

        client = portal_client(obj)
        return client and {
            "id": str(client.pk), "client_code": client.client_code, "display_name": client.display_name,
        }

    def get_role_slugs(self, obj):
        return sorted(obj.active_role_slugs)

    def get_permissions(self, obj):
        return sorted(obj.compiled_permissions)

    def get_two_factor_enabled(self, obj):
        from accounts.services.two_factor import two_factor_enabled

        return two_factor_enabled(obj)

    def get_two_factor_required(self, obj):
        from accounts.services.two_factor import two_factor_required

        return two_factor_required(obj)
