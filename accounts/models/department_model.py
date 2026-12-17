"""
accounts/models/department_model.py
===================================

Models for organizational structure:
- Department: Operational units within a branch (Reception, Finance, etc.)
- Company:    The top-level tenant (the radio station group).
- Branch:     A physical location or station under a company.
"""
from django.db import models
from core.files import RandomUploadPath
from core.validators.uploads import validate_image_upload

from core.models import BaseModel


class Department(BaseModel):
    """
    Spec section 3: Departments Structure.
    (Reception, Finance, Programs, Presenters, etc.)
    """
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(
        max_length=10, unique=True, 
        help_text="Short code, e.g. FIN, RCP, PGM."
    )
    head = models.ForeignKey(
        "accounts.User",
        related_name="departments_headed",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    is_active = models.BooleanField(default=True)

    class Meta(BaseModel.Meta):
        ordering = ["name"]

    def __str__(self):
        return self.name


class Company(BaseModel):
    """
    The top-level tenant (e.g., a Radio Station Group).
    DTL/System Admins manage these.
    """
    name = models.CharField(max_length=150, unique=True)
    code = models.CharField(max_length=20, unique=True)
    # Note: ImageField requires the 'Pillow' package to be installed.
    logo = models.ImageField(upload_to=RandomUploadPath("company_logos"), validators=[validate_image_upload], null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta(BaseModel.Meta):
        ordering = ["name"]
        verbose_name_plural = "Companies"

    def __str__(self):
        return self.name


class Branch(BaseModel):
    """
    A physical location or channel under a Company.
    Company Admins manage these.
    """
    company = models.ForeignKey(
        Company, related_name="branches", on_delete=models.CASCADE
    )
    name = models.CharField(max_length=150)
    location = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta(BaseModel.Meta):
        ordering = ["name"]
        unique_together = ("company", "name")

    def __str__(self):
        return f"{self.name} ({self.company.name})"


__all__ = ["Department", "Company", "Branch"]