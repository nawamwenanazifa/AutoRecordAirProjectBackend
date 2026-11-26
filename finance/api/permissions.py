"""
finance/api/permissions.py
==========================

Module-specific DRF permission classes for Finance.

Uses the Permission() factory from core.permissions.base and the four
existing FinancePermission codes:
    VIEW_PAYMENT          — read access to any finance record
    RECORD_PAYMENT        — create/write actions (invoices, payments, expenses, budgets)
    CONFIRM_PAYMENT       — approval actions (payment confirmation, budget approval)
    VIEW_FINANCIAL_REPORTS — reports

These four coarse codes cover every endpoint in the module. If a real
need for finer granularity arises, add codes to FinancePermission and
update accounts.utils.compile_permissions_for_role.
"""
from core.constants.permissions.finance_permissions import FinancePermission
from core.constants.roles.roles import RECEPTION
from core.permissions.base import AnyOf, HasAnyRoleSlug, Permission

CanViewFinance = Permission(FinancePermission.VIEW_PAYMENT)
CanRecordFinance = Permission(FinancePermission.RECORD_PAYMENT)
CanConfirmPayment = Permission(FinancePermission.CONFIRM_PAYMENT)
CanViewFinanceReports = Permission(FinancePermission.VIEW_FINANCIAL_REPORTS)

# Reception may issue invoices and view invoice lists/details. These
# invoice-scoped permissions avoid widening the shared finance permissions
# used by payments, expenses, and budgets.
_ReceptionRole = type("ReceptionRole", (HasAnyRoleSlug,), {"required_roles": (RECEPTION,)})
CanViewInvoices = type(
    "CanViewInvoices", (AnyOf,), {"permission_classes": (CanViewFinance, _ReceptionRole)}
)
CanRecordInvoices = type(
    "CanRecordInvoices", (AnyOf,), {"permission_classes": (CanRecordFinance, _ReceptionRole)}
)

__all__ = [
    "CanConfirmPayment",
    "CanRecordFinance",
    "CanRecordInvoices",
    "CanViewFinance",
    "CanViewInvoices",
    "CanViewFinanceReports",
]
