"""
reports/api/permissions.py
==========================
Permission classes for the Reports module.

Financial reports are limited to Finance and senior management (§2.C,
§4 "Finance: generate reports"); operational reports to management.
"""
from core.permissions import Capability

CanViewFinancialReports = Capability("reports.financial")
CanViewOperationalReports = Capability("reports.operational")

__all__ = ["CanViewFinancialReports", "CanViewOperationalReports"]
