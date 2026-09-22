"""accounts/utils.py - maps a Role's coarse RBAC flags onto the
granular permission codes defined in core/constants/permissions/.
Coarse today, granular-ready: once a module needs per-permission
overrides instead of blanket flags, extend Role with a M2M and this
function reads that instead."""
from core.constants.permissions.clients_permissions import ClientPermission
from core.constants.permissions.finance_permissions import FinancePermission
from core.constants.permissions.hr_permissions import HRPermission
from core.constants.permissions.programs_permissions import ProgramPermission
from core.constants.permissions.reports_permissions import ReportPermission
from core.constants.permissions.requisitions_permissions import RequisitionPermission
from core.constants.permissions.user_management_permissions import UserManagementPermission


def compile_permissions_for_role(role) -> frozenset[str]:
    if role is None:
        return frozenset()

    codes: set = set()

    if role.can_view:
        codes |= {
            ClientPermission.VIEW_CLIENT, ProgramPermission.VIEW_PROGRAM,
            FinancePermission.VIEW_PAYMENT, HRPermission.VIEW_STAFF,
            UserManagementPermission.VIEW_USER,
        }
    if role.can_create:
        codes |= {
            ClientPermission.CREATE_CLIENT, ProgramPermission.CREATE_PROGRAM,
            FinancePermission.RECORD_PAYMENT, HRPermission.REGISTER_STAFF,
            RequisitionPermission.CREATE_REQUISITION, UserManagementPermission.CREATE_USER,
        }
    if role.can_update:
        codes |= {
            ClientPermission.UPDATE_CLIENT, ProgramPermission.UPDATE_PROGRAM,
            HRPermission.UPDATE_STAFF, UserManagementPermission.UPDATE_USER,
            RequisitionPermission.EXECUTE_PAYMENT,
        }
    if role.can_approve:
        codes |= {
            ClientPermission.CHANGE_CLIENT_STATUS, ProgramPermission.APPROVE_PROGRAM_SCHEDULING,
            FinancePermission.CONFIRM_PAYMENT, RequisitionPermission.REVIEW_REQUISITION,
            RequisitionPermission.APPROVE_REQUISITION, RequisitionPermission.AUTHORIZE_PAYMENT,
        }
    if role.can_delete:
        codes |= {ClientPermission.DELETE_CLIENT, ProgramPermission.DELETE_PROGRAM}
    if role.can_report:
        codes |= {
            ClientPermission.VIEW_CLIENT_REPORTS, FinancePermission.VIEW_FINANCIAL_REPORTS,
            HRPermission.VIEW_STAFF_ACTIVITY_LOGS, RequisitionPermission.VIEW_REQUISITION_REPORTS,
            ReportPermission.VIEW_OPERATIONAL_REPORTS, ReportPermission.VIEW_FINANCIAL_ANALYTICS,
        }

    return frozenset(str(c.value if hasattr(c, "value") else c) for c in codes)