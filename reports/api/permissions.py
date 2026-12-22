"""
reports/api/permissions.py
==========================
Permission classes for the Reports module.

Financial reports are limited to Finance and senior management (§2.C,
§4 "Finance: generate reports"); operational reports to management.
The section 2.F analytics page has its own right, so the Programs
Director can follow revenue without opening the accounts.
"""
from core.permissions import Capability

CanViewAnalytics = Capability("reports.analytics")
CanViewFinancialReports = Capability("reports.financial")
CanViewOperationalReports = Capability("reports.operational")
CanViewReceivables = Capability("reports.receivables")
CanViewPayables = Capability("reports.payables")

__all__ = [
    "CanViewAnalytics",
    "CanViewFinancialReports",
    "CanViewOperationalReports",
    "CanViewPayables",
    "CanViewReceivables",
]
