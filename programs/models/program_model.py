"""
programs/models/program_model.py — §2.B.

A broadcast template: what it is, how often it airs, what it costs,
how long it runs, and whether the Programs Director has approved it
for scheduling.
"""
from django.conf import settings
from django.db import models

from core.constants.choices import ApprovalStatus, Frequency
from core.models import BaseModel
from programs.managers.program_manager import (
    ActiveProgramManager,
    AllProgramManager,
)
from programs.models.program_category_model import ProgramCategory


class Program(BaseModel):
    name = models.CharField(max_length=150)
    category = models.ForeignKey(
        ProgramCategory, related_name="programs",
        on_delete=models.PROTECT,
    )
    # Revenue the program earns is reported under this department (§2.C).
    department = models.ForeignKey(
        "accounts.Department", related_name="programs",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    frequency = models.CharField(max_length=10, choices=Frequency.choices)
    amount = models.DecimalField(
        max_digits=12, decimal_places=2,
        help_text="Pricing per airing (§2.B).",
    )
    duration_minutes = models.PositiveIntegerField(
        help_text="§2.B 'Airtime duration tracking'.",
    )
    description = models.TextField(blank=True, default="")

    # NEW: Assign Producer and Presenter to every Program
    producer = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="produced_programs",
        null=True, blank=True, on_delete=models.SET_NULL,
        help_text="The producer assigned to this program."
    )
    presenter = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="presented_programs",
        null=True, blank=True, on_delete=models.SET_NULL,
        help_text="The main presenter for this program."
    )

    # §2.B 'Program approval workflow (Programs Director)'
    approval_status = models.CharField(
        max_length=10, choices=ApprovalStatus.choices,
        default=ApprovalStatus.PENDING, db_index=True,
    )
    payment_confirmed = models.BooleanField(default=False)
    is_cleared = models.BooleanField(default=False)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="programs_approved",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default="")

    objects = ActiveProgramManager()
    all_objects = AllProgramManager()

    class Meta(BaseModel.Meta):
        ordering = ["name"]
        indexes = [
            models.Index(fields=["approval_status"]),
            models.Index(fields=["category", "approval_status"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.category.name})"
