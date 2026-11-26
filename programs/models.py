from django.db import models
from core.models import BaseModel


class ProgramCategory(BaseModel):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Program Category"
        verbose_name_plural = "Program Categories"

    def __str__(self):
        return self.name


class Program(BaseModel):
    name = models.CharField(max_length=150)
    category = models.ForeignKey(
        ProgramCategory, 
        on_delete=models.PROTECT, 
        related_name="programs"
    )
    frequency = models.CharField(
        max_length=20,
        choices=[("daily", "Daily"), ("weekly", "Weekly"), ("monthly", "Monthly")],
        default="daily"
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    duration_minutes = models.PositiveIntegerField(default=30)
    description = models.TextField(blank=True)
    
    # Program Approval & Status
    approval_status = models.CharField(
        max_length=20,
        choices=[("pending", "Pending"), ("approved", "Approved"), ("rejected", "Rejected")],
        default="pending",
        db_index=True
    )
    
    # Soft Delete Flag
    is_active = models.BooleanField(default=True, help_text="Soft delete flag")

    class Meta:
        ordering = ["name"]
        verbose_name = "Program"
        verbose_name_plural = "Programs"

    def __str__(self):
        return f"{self.name} ({self.get_frequency_display()})"