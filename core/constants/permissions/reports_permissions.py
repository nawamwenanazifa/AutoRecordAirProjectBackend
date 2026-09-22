"""Granular permission codes for the Reporting & Analytics module (2.F)."""
from django.db import models


class ReportPermission(models.TextChoices):
    VIEW_OPERATIONAL_REPORTS = "reports:view_operational", "View operational reports"
    VIEW_FINANCIAL_ANALYTICS = "reports:view_financial_analytics", "View financial analytics"
    EXPORT_REPORTS = "reports:export", "Export reports"


__all__ = ["ReportPermission"]