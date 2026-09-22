"""accounts/models/department_model.py — spec section 3, Departments
Structure (Reception, Finance, Programs, Presenters, Station
Manager's office, Director's office, and any other operational unit)."""
from django.db import models

from core.models import BaseModel


class Department(BaseModel):
    name = models.CharField(max_length=100, unique=True)
    code = models.CharField(max_length=10, unique=True, help_text="Short code, e.g. FIN, RCP, PGM.")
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