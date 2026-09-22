"""Granular permission codes for the Payment & Finance module (2.C)."""
from django.db import models


class FinancePermission(models.TextChoices):
    VIEW_PAYMENT = "finance:view_payment", "View payment"
    RECORD_PAYMENT = "finance:record_payment", "Record payment"
    CONFIRM_PAYMENT = "finance:confirm_payment", "Confirm payment"
    VIEW_FINANCIAL_REPORTS = "finance:view_reports", "View financial reports"
    MANAGE_BUDGET = "finance:manage_budget", "Manage budget"


__all__ = ["FinancePermission"]