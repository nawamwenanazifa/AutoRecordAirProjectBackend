"""programs/models/presenter_assignment_model.py — §2.B 'Presenter assignment'."""
from django.conf import settings
from django.db import models

from core.models import BaseModel
from programs.models.program_model import Program


class PresenterAssignment(BaseModel):
    """A recurring presenter bound to a program. A specific airtime slot
    may override with a one-off presenter."""
    program = models.ForeignKey(
        Program, related_name="presenter_assignments",
        on_delete=models.CASCADE,
    )
    presenter = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="program_assignments",
        on_delete=models.CASCADE,
    )
    is_primary = models.BooleanField(default=False)
    assigned_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="+",
        null=True, on_delete=models.SET_NULL,
    )

    class Meta(BaseModel.Meta):
        ordering = ["-is_primary", "presenter__first_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["program", "presenter"],
                condition=models.Q(is_deleted=False),
                name="unique_presenter_per_program",
            ),
            models.UniqueConstraint(
                fields=["program"],
                condition=models.Q(is_primary=True, is_deleted=False),
                name="unique_primary_presenter_per_program",
            ),
        ]

    def __str__(self):
        return f"{self.presenter} → {self.program}"