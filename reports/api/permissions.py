"""
reports/api/permissions.py
==========================
Permission classes for the Reports module.

Financial reports are limited to Finance and senior management (§2.C,
§4 "Finance: generate reports"); operational reports to management.
"""
from core.constants.roles.role_groups import FINANCE_VIEWERS, OPERATIONAL_REPORT_VIEWERS
from core.permissions import RoleRequired

CanViewFinancialReports = RoleRequired(FINANCE_VIEWERS)
CanViewOperationalReports = RoleRequired(OPERATIONAL_REPORT_VIEWERS)

__all__ = ["CanViewFinancialReports", "CanViewOperationalReports"]
