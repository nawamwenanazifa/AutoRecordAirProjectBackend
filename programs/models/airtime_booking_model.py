"""
programs/models/airtime_booking_model.py — §2.B + §2.E.

One booking as the scheduler agreed it: how often it airs, on which days
and at what times, how long each airing runs, and over which period. The
individual airings are AirtimeSlot rows pointing back here, so any slot
can say which booking it is part of and what that booking's terms were.
"""
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from clients.models import Client
from core.models import BaseModel
from programs.constants import BookingFrequency
from programs.models.program_model import Program


class AirtimeBooking(BaseModel):
    program = models.ForeignKey(
        Program, related_name="airtime_bookings", on_delete=models.PROTECT,
    )
    client = models.ForeignKey(
        Client, related_name="airtime_bookings", on_delete=models.PROTECT,
    )
    enrollment = models.ForeignKey(
        "products.Enrollment", related_name="airtime_bookings",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    presenter = models.ForeignKey(
        settings.AUTH_USER_MODEL, related_name="airtime_bookings_presented",
        null=True, blank=True, on_delete=models.SET_NULL,
    )
    frequency = models.CharField(max_length=10, choices=BookingFrequency.choices)
    period_start = models.DateField()
    period_end = models.DateField()
    weekdays = models.JSONField(
        default=list, blank=True,
        help_text="Weekly bookings only: days it airs, 0 = Monday to 6 = Sunday.",
    )
    times = models.JSONField(help_text="Start times on each day, as HH:MM strings.")
    duration_seconds = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="How long each airing runs.",
    )
    total_airings = models.PositiveIntegerField()
    instructions = models.TextField(
        blank=True, default="",
        help_text="Notes for the presenter and studio. Not shown to the client.",
    )

    class Meta(BaseModel.Meta):
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(period_end__gte=models.F("period_start")),
                name="airtime_booking_period_in_order",
            ),
        ]

    def __str__(self):
        return f"{self.program.name}: {self.get_frequency_display()} from {self.period_start}"
