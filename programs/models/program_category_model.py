"""programs/models/program_category_model.py — §2.B."""
from django.db import models

from core.models import BaseModel


class ProgramCategory(BaseModel):
    """News, Sports, Talk Shows, Advertisements, etc. (§2.B)."""

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta(BaseModel.Meta):
        ordering = ["name"]
        verbose_name = "Program category"
        verbose_name_plural = "Program categories"

    def __str__(self):
        return self.name