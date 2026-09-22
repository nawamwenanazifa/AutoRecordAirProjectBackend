"""core/constants/choices.py — TextChoices shared by more than one
app. A choice used by only one model stays local to that model —
only promote a choice here once a second app needs the same set."""
from django.db import models


class Frequency(models.TextChoices):
    """Used by clients (program preference) and, later, programs
    (airtime scheduling) — spec section 2.A / 2.B."""

    DAILY = "daily", "Daily"
    WEEKLY = "weekly", "Weekly"
    MONTHLY = "monthly", "Monthly"


class ApprovalStatus(models.TextChoices):
    """Used by the programs approval workflow and the requisitions
    module — spec section 2.E and the Requisition & Payment
    Authorization Module."""

    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    DECLINED = "declined", "Declined"


class PaymentMethod(models.TextChoices):
    """Used by the finance module (spec section 2.C: Cash, Bank
    transfer, Mobile money, Cheque)."""

    CASH = "cash", "Cash"
    BANK_TRANSFER = "bank_transfer", "Bank transfer"
    MOBILE_MONEY = "mobile_money", "Mobile money"
    CHEQUE = "cheque", "Cheque"


__all__ = ["ApprovalStatus", "Frequency", "PaymentMethod"]