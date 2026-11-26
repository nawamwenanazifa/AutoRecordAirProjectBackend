"""accounts/utils.py — compile a Role's coarse flags into granular permission codes."""
from core.constants.permissions.clients_permissions import ClientPermission
from core.constants.permissions.finance_permissions import FinancePermission
from core.constants.permissions.hr_permissions import HRPermission
from core.constants.permissions.programs_permissions import ProgramPermission
from core.constants.permissions.reports_permissions import ReportPermission
from core.constants.permissions.requisitions_permissions import RequisitionPermission
from core.constants.permissions.user_management_permissions import UserManagementPermission


def compile_permissions_for_role(role):
    if role is None:
        return frozenset()

    codes = set()

    # --- can_view: read-only access to any entity this role can see ---------
    if role.can_view:
        codes |= {
            ClientPermission.VIEW_CLIENT.value,
            ProgramPermission.VIEW_PROGRAM.value,
            FinancePermission.VIEW_PAYMENT.value,
            HRPermission.VIEW_STAFF.value,
            UserManagementPermission.VIEW_USER.value,
        }

    # --- can_create: create new records ------------------------------------
    if role.can_create:
        codes |= {
            ClientPermission.CREATE_CLIENT.value,
            ProgramPermission.CREATE_PROGRAM.value,
            FinancePermission.RECORD_PAYMENT.value,
            HRPermission.REGISTER_STAFF.value,
            HRPermission.RECORD_ATTENDANCE.value,
            HRPermission.CREATE_PERFORMANCE_REVIEW.value,
            HRPermission.MANAGE_SALARY.value,
            RequisitionPermission.CREATE_REQUISITION.value,
            UserManagementPermission.CREATE_USER.value,
        }

    # --- can_update: modify existing records -------------------------------
    if role.can_update:
        codes |= {
            ClientPermission.UPDATE_CLIENT.value,
            ProgramPermission.UPDATE_PROGRAM.value,
            ProgramPermission.LOG_AIRTIME_COMPLETION.value,
            HRPermission.UPDATE_STAFF.value,
            HRPermission.RECORD_ATTENDANCE.value,
            UserManagementPermission.UPDATE_USER.value,
            RequisitionPermission.EXECUTE_PAYMENT.value,
        }

    # --- can_approve: approve workflows ------------------------------------
    if role.can_approve:
        codes |= {
            ClientPermission.CHANGE_CLIENT_STATUS.value,
            ProgramPermission.APPROVE_PROGRAM_SCHEDULING.value,
            ProgramPermission.CLEAR_AIRTIME.value,
            FinancePermission.CONFIRM_PAYMENT.value,
            HRPermission.APPROVE_LEAVE.value,
            HRPermission.VIEW_SALARY.value,
            RequisitionPermission.REVIEW_REQUISITION.value,
            RequisitionPermission.APPROVE_REQUISITION.value,
            RequisitionPermission.AUTHORIZE_PAYMENT.value,
        }

    # --- can_delete: destructive operations --------------------------------
    if role.can_delete:
        codes |= {
            ClientPermission.DELETE_CLIENT.value,
            ProgramPermission.DELETE_PROGRAM.value,
        }

    # --- can_report: cross-cutting reporting access ------------------------
    if role.can_report:
        codes |= {
            ClientPermission.VIEW_CLIENT_REPORTS.value,
            FinancePermission.VIEW_FINANCIAL_REPORTS.value,
            HRPermission.VIEW_ACTIVITY_LOGS.value,
            RequisitionPermission.VIEW_REQUISITION_REPORTS.value,
            ReportPermission.VIEW_OPERATIONAL_REPORTS.value,
            ReportPermission.VIEW_FINANCIAL_ANALYTICS.value,
        }

    return frozenset(codes)

