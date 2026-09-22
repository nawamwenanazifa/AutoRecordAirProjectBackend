"""accounts/models/user_model.py - extends Django's user with the
department/role linkage every module needs for RBAC and audit
attribution (spec section 2.D)."""
from django.contrib.auth.models import AbstractUser
from django.db import models

from accounts.managers.user_manager import UserManager
from accounts.models.department_model import Department
from accounts.models.role_model import Role
from accounts.utils import compile_permissions_for_role
from core.validators.fields import phone_number_validator


class User(AbstractUser):
    email = models.EmailField(unique=True)
    employee_id = models.CharField(max_length=20, unique=True, null=True, blank=True)
    phone_number = models.CharField(max_length=20, blank=True, validators=[phone_number_validator])
    department = models.ForeignKey(Department, related_name="staff", null=True, blank=True, on_delete=models.SET_NULL)
    role = models.ForeignKey(Role, related_name="users", null=True, blank=True, on_delete=models.SET_NULL)
    is_active_staff = models.BooleanField(default=True, help_text="Employment status, distinct from is_active (login access).")

    objects = UserManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["email"]

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def active_role_slugs(self) -> frozenset:
        """Read by core.permissions role checks. Single-role today -
        returns a set so multi-role support later is additive, not a
        breaking change to every permission class."""
        return frozenset({self.role.name}) if self.role_id else frozenset()

    @property
    def compiled_permissions(self) -> frozenset:
        """Read by core.permissions.HasPermissionCode and friends."""
        return compile_permissions_for_role(self.role)