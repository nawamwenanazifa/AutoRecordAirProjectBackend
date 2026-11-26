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


__all__ = ["ClearanceStatus"]