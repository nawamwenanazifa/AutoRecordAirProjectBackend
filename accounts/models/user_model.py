"""accounts/models/user_model.py"""
from django.contrib.auth.models import AbstractUser
from django.db import models

from accounts.managers.user_manager import UserManager
from accounts.models.department_model import Department
from accounts.models.role_model import Role
from core.constants.choices import Nationality
from core.models.contact_fields import ContactEmailField, PhoneNumberField


class User(AbstractUser):
    """A staff member (employee) of the station.

    Being an employee and being a system user are separate. Every row is
    an employee; only rows with ``has_system_access`` can sign in. HR
    registers employees without a login, and someone holding the
    ``staff.grant_access`` right later gives them a username, password,
    role and rights (accounts.services.grant_system_access).

        is_active_staff   employed (False once they leave)
        has_system_access may sign in (False for employees without a login)
        is_active         Django's switch; False blocks everything
    """

    # Employees without a login may have no email address.
    email = ContactEmailField(unique=True, null=True, blank=True)
    employee_id = models.CharField(max_length=20, unique=True, null=True, blank=True)
    phone_number = PhoneNumberField(blank=True)
    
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
    # Set only on a client's own login (role "client"): the one client whose
    # invoices, payments and schedule this person may see.
    client = models.ForeignKey(
        "clients.Client", related_name="portal_users",
        null=True, blank=True, on_delete=models.PROTECT,
        help_text="The client this login belongs to. Empty for staff.",
    )
    # HR details: what the employee does and how PAYE applies to them.
    employee_type = models.ForeignKey(
        "hr.EmployeeType", related_name="employees",
        null=True, blank=True, on_delete=models.PROTECT,
        help_text="Job category from HR > Settings > Employee types.",
    )
    job_title = models.CharField(max_length=120, blank=True, default="")
    nationality = models.CharField(
        max_length=20, choices=Nationality.choices, default=Nationality.UGANDAN,
        help_text="Decides which PAYE bands apply.",
    )
    is_active_staff = models.BooleanField(
        default=True,
        help_text="Employment status, distinct from is_active (login access).",
    )
    has_system_access = models.BooleanField(
        default=False,
        db_index=True,
        help_text="May sign in. Employees are registered without a login; access is granted separately.",
    )
    access_granted_at = models.DateTimeField(null=True, blank=True)
    access_granted_by = models.ForeignKey(
        "self", related_name="+", null=True, blank=True, on_delete=models.SET_NULL,
    )

    objects = UserManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["email"]

    def __str__(self):
        return self.get_full_name() or self.username

    def save(self, *args, **kwargs):
        # Unique column: store "no email" as NULL, never as "".
        if not self.email:
            self.email = None
        super().save(*args, **kwargs)

    @property
    def can_sign_in(self):
        return bool(self.is_active and (self.has_system_access or self.is_superuser))

    @property
    def active_role_slugs(self):
        return frozenset([self.role.name]) if self.role_id else frozenset()

    @property
    def compiled_permissions(self):
        """Capability codes this user has (core/access): role defaults,
        then role overrides and this user's overrides from Settings."""
        from core.access import effective_capabilities

        return effective_capabilities(self)
