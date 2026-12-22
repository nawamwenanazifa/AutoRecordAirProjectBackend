"""
programs/constants.py
=====================

Module-local choices for the Program & Airtime module (§2.B).

Frequency and ApprovalStatus are shared with clients.ClientProgramPreference
and other modules — they live in core.constants.choices. ClearanceStatus
is specific to airtime scheduling and stays here.
"""
from django.db import models


class ClearanceStatus(models.TextChoices):
    """§2.E — clearance state of a scheduled airtime slot.

    PENDING  — created, awaiting Programs Director clearance
    CLEARED  — cleared for broadcast
    BLOCKED  — blocked (payment or approval rescinded)
    """
    PENDING = "pending", "Pending"
    CLEARED = "cleared", "Cleared"
    BLOCKED = "blocked", "Blocked"


class BookingFrequency(models.TextChoices):
    """How often a scheduled booking airs."""
    ONCE = "once", "One-off"
    DAILY = "daily", "Daily"
    WEEKLY = "weekly", "Weekly"
    MONTHLY = "monthly", "Monthly"


class CustomerConfirmationStatus(models.TextChoices):
    """Whether the customer has confirmed that an aired show really ran.

    PENDING   — not yet confirmed by the customer
    CONFIRMED — the customer confirmed the show was done
    DISPUTED  — the customer says the show did not run as booked
    """
    PENDING = "pending", "Awaiting customer"
    CONFIRMED = "confirmed", "Confirmed by customer"
    DISPUTED = "disputed", "Disputed by customer"


class ConfirmationChannel(models.TextChoices):
    """How the customer's confirmation reached the station."""
    PHONE = "phone", "Phone call"
    IN_PERSON = "in_person", "In person (signed)"
    SMS = "sms", "SMS"
    WHATSAPP = "whatsapp", "WhatsApp"
    EMAIL = "email", "Email"


__all__ = ["BookingFrequency", "ClearanceStatus", "ConfirmationChannel", "CustomerConfirmationStatus"]