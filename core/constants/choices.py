"""core/constants/choices.py — shared TextChoices across modules."""
from django.db import models


class Frequency(models.TextChoices):
    """§2.A / §2.B — program and preference frequency."""
    DAILY = "daily", "Daily"
    WEEKLY = "weekly", "Weekly"
    MONTHLY = "monthly", "Monthly"


class ApprovalStatus(models.TextChoices):
    """§2.B — coarse tri-state review result.

    Not used by the requisition lifecycle, which has its own 11-state enum.
    """
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"


class PaymentMethod(models.TextChoices):
    """§2.C — the four payment methods the station accepts."""
    CASH = "cash", "Cash"
    BANK_TRANSFER = "bank_transfer", "Bank transfer"
    MOBILE_MONEY = "mobile_money", "Mobile money"
    CHEQUE = "cheque", "Cheque"


class Nationality(models.TextChoices):
    """Tax residency for PAYE: Uganda Revenue Authority bands differ for
    residents and non-residents. Kept on the employee record."""
    UGANDAN = "ugandan", "Ugandan"
    NON_UGANDAN = "non_ugandan", "Non-Ugandan"


__all__ = ["ApprovalStatus", "Frequency", "Nationality", "PaymentMethod"]