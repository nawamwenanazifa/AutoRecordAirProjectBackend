"""
core/constants/permissions/__init__.py
======================================

Aggregates every application's permission codes into one flat set so
``core.permissions.base.HasPermissionCode`` can validate at import
time that a view is checking against a code that actually exists.

Naming note
-----------
- ``clients_permissions`` (plural)  → underlying business module
- ``user_permissions``              → User facade (individuals)
- ``company_permissions``           → Company facade (companies)
"""
# --- Business module permissions (§2.A–§2.F + Requisition) ---------------
from core.constants.permissions.clients_permissions import ClientPermission
from core.constants.permissions.finance_permissions import FinancePermission
from core.constants.permissions.hr_permissions import HRPermission
from core.constants.permissions.programs_permissions import ProgramPermission
from core.constants.permissions.reports_permissions import ReportPermission
from core.constants.permissions.requisitions_permissions import RequisitionPermission
from core.constants.permissions.user_management_permissions import UserManagementPermission

# --- Facade application permissions ---------------------------------------
from core.constants.permissions.company_permissions import CompanyPermission
from core.constants.permissions.employee_permissions import EmployeePermission
from core.constants.permissions.membership_permissions import MembershipPermission
from core.constants.permissions.user_permissions import UserPermission


# =============================================================================
# THE AGGREGATE
# -----------------------------------------------------------------------------
# Every valid permission code in the system. HasPermissionCode and the
# Permission() factory validate against this — a typo in a view's
# permission_classes list fails at import time, not at request time.
# =============================================================================

ALL_PERMISSIONS = frozenset(
    # Business modules
    {c.value for c in ClientPermission}
    | {c.value for c in ProgramPermission}
    | {c.value for c in FinancePermission}
    | {c.value for c in HRPermission}
    | {c.value for c in RequisitionPermission}
    | {c.value for c in ReportPermission}
    | {c.value for c in UserManagementPermission}
    # Facade applications
    | {c.value for c in CompanyPermission}
    | {c.value for c in UserPermission}
    | {c.value for c in MembershipPermission}
    | {c.value for c in EmployeePermission}
)


__all__ = [
    # Business modules
    "ClientPermission",
    "FinancePermission",
    "HRPermission",
    "ProgramPermission",
    "ReportPermission",
    "RequisitionPermission",
    "UserManagementPermission",
    # Facade applications
    "CompanyPermission",
    "EmployeePermission",
    "MembershipPermission",
    "UserPermission",
    # Aggregate
    "ALL_PERMISSIONS",
]