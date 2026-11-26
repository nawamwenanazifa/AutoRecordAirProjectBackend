"""
finance/constants.py
====================

Module-local choices for the Payment & Finance module (§2.C).

PaymentMethod is shared with the requisition workflow and lives in
core.constants.choices — import it from there, never redeclare it.
Everything below is finance-specific.
"""
from django.db import models


# =============================================================================
# INVOICE (§2.C 'Invoice generation')
# =============================================================================

class InvoiceStatus(models.TextChoices):
    """Invoice lifecycle.

        DRAFT     — created but not yet issued to the client
        ISSUED    — sent to the client, awaiting payment
        PARTIAL   — some payments confirmed, less than the amount due
        PAID      — total confirmed payments equal the amount due
        OVERDUE   — past due_at and not paid in full
        CANCELLED — withdrawn by Finance

    Transitions are enforced in finance.services.invoice_service.
    """
    DRAFT = "draft", "Draft"
    ISSUED = "issued", "Issued"
    PARTIAL = "partial", "Partially paid"
    PAID = "paid", "Paid"
    OVERDUE = "overdue", "Overdue"
    CANCELLED = "cancelled", "Cancelled"


# =============================================================================
# REVENUE CATEGORY (§2.C 'Revenue categorization')
# =============================================================================

class RevenueCategory(models.TextChoices):
    """What kind of revenue an invoice represents. Used to group revenue
    reports (§2.C 'Revenue by program', 'Revenue by department')."""
    ADVERTISEMENT = "advertisement", "Advertisement"
    SPONSORSHIP = "sponsorship", "Sponsorship"
    PROGRAMME_FEES = "programme_fees", "Programme fees"
    CONTRACT = "contract", "Contract"
    OTHER = "other", "Other"


# =============================================================================
# EXPENSE (§2.C 'Expense recording')
# =============================================================================

class ExpenseCategory(models.TextChoices):
    """What a single expense was for. Categories are fixed; if the client
    later needs custom ones, migrate to a lookup model then."""
    EQUIPMENT = "equipment", "Equipment"
    MARKETING = "marketing", "Marketing"
    UTILITIES = "utilities", "Utilities"
    MAINTENANCE = "maintenance", "Maintenance"
    TRANSPORT = "transport", "Transport"
    SALARIES = "salaries", "Salaries"
    LICENSING = "licensing", "Licensing & permits"
    OTHER = "other", "Other"


# =============================================================================
# BUDGET (§2.C 'Budget tracking')
# =============================================================================

class BudgetStatus(models.TextChoices):
    """Budget lifecycle. A budget moves from DRAFT through APPROVED to
    CLOSED. Approvals go through the Director / Station Manager chain."""
    DRAFT = "draft", "Draft"
    APPROVED = "approved", "Approved"
    CLOSED = "closed", "Closed"


__all__ = [
    "BudgetStatus",
    "ExpenseCategory",
    "InvoiceStatus",
    "RevenueCategory",
]