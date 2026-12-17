"""
hr/models/employee_type_model.py
================================

The kinds of employee the station has (Presenter, Producer, Technician,
Accountant ...). HR keeps this list under HR > Settings > Employee types
and picks one for each employee.

An employee type is a job category, not a system role: it says what the
person does, while ``accounts.Role`` (granted with system access) says
what they may do in the system. Employees without a login still have a
type.
"""
from django.db import models

from core.models import BaseModel


class EmployeeType(BaseModel):
    name = models.CharField(max_length=80)
    description = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["name"]
        verbose_name = "Employee type"
        verbose_name_plural = "Employee types"
        constraints = [
            models.UniqueConstraint(
                models.functions.Lower("name"),
                condition=models.Q(is_deleted=False),
                name="unique_live_employee_type_name",
            ),
        ]

    def __str__(self):
        return self.name


__all__ = ["EmployeeType"]
