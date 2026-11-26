from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils.text import slugify
from core.models import BaseModel


class Role(BaseModel):
    name = models.CharField(max_length=50, unique=True)
    slug = models.SlugField(max_length=50, unique=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Department(BaseModel):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=20, unique=True)

    def __str__(self):
        return self.name


class User(AbstractUser):
    role = models.ForeignKey(
        Role, on_delete=models.SET_NULL, null=True, blank=True, related_name="users"
    )
    department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="users"
    )
    phone_number = models.CharField(max_length=20, blank=True)
    is_active_staff = models.BooleanField(default=True)
    
    employee_id = models.CharField(max_length=50, blank=True, null=True, help_text="Staff ID number.")

    # Existing 'company' field — the DB already has a column named 'company'.
    # We don't know what it points to exactly, so we assume it links to 'clients.Client'.
    company = models.ForeignKey(
        "clients.Client",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
        help_text="The company this staff member belongs to."
    )

    @property
    def active_role_slugs(self):
        if self.role:
            return frozenset([self.role.slug or self.role.name])
        return frozenset()

    def __str__(self):
        return self.get_full_name() or self.username