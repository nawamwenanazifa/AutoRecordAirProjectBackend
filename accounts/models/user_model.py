"""accounts/models/user_model.py"""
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
    
    company = models.ForeignKey(
        "accounts.Company",
        related_name="employees",
        null=True, blank=True, on_delete=models.SET_NULL,
        help_text="The company this staff member works for."
    )
    
    department = models.ForeignKey(
        Department, related_name="staff",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    role = models.ForeignKey(
        Role, related_name="users",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    is_active_staff = models.BooleanField(
        default=True,
        help_text="Employment status, distinct from is_active (login access).",
    )

    objects = UserManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["email"]

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def active_role_slugs(self):
        return frozenset([self.role.name]) if self.role_id else frozenset()

    @property
    def compiled_permissions(self):
        """Role permissions, then this user's overrides (UserPermission):
        a granted override adds the code, a revoked one removes it."""
        cached = getattr(self, "_compiled_permissions_cache", None)
        if cached is not None:
            return cached
        codes = set(compile_permissions_for_role(self.role))
        if self.pk:
            for code, granted in self.custom_permissions.filter(
                is_deleted=False,
            ).values_list("permission_code", "granted"):
                if granted:
                    codes.add(code)
                else:
                    codes.discard(code)
        self._compiled_permissions_cache = frozenset(codes)
        return self._compiled_permissions_cache
