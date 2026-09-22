"""
core/constants/permissions/__init__.py

Aggregates every module's permission codes into one flat set so
core.permissions.base can validate that a runtime permission check
references a permission that actually exists.
"""
from core.constants.permissions.clients_permissions import ClientPermission
from core.constants.permissions.finance_permissions import FinancePermission
from core.constants.permissions.hr_permissions import HRPermission
from core.constants.permissions.programs_permissions import ProgramPermission
from core.constants.permissions.reports_permissions import ReportPermission
from core.constants.permissions.requisitions_permissions import RequisitionPermission
from core.constants.permissions.user_management_permissions import UserManagementPermission

ALL_PERMISSIONS = frozenset(
    {choice.value for choice in ClientPermission}
    | {choice.value for choice in ProgramPermission}
    | {choice.value for choice in FinancePermission}
    | {choice.value for choice in HRPermission}
    | {choice.value for choice in RequisitionPermission}
    | {choice.value for choice in ReportPermission}
    | {choice.value for choice in UserManagementPermission}
)

__all__ = [
    "ALL_PERMISSIONS", "ClientPermission", "FinancePermission", "HRPermission",
    "ProgramPermission", "ReportPermission", "RequisitionPermission",
    "UserManagementPermission",
]