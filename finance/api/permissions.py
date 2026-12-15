"""
finance/api/permissions.py
==========================
DRF permission classes for the Payment & Finance module.

Access follows the RBAC table (§4) and the payment workflow (§2.E):

    View money tables / finance reports  Finance, Accountant, Finance Manager,
                                         Station Manager, Director, Admin
    Raise invoices, record money in      Reception / sales desk + Finance desk
    Confirm or reject a payment          Finance desk (never the recorder)
    Write expenses, refunds, POs         Finance desk
    Authorize money going out            Finance Manager, Station Manager, Director

These were previously coarse permission codes compiled from each
role's view/create/approve flags, which let roles such as Presenter
read every payment.
"""
from core.constants.roles.role_groups import (
    CLIENT_DESK,
    FINANCE_AUTHORIZERS,
    FINANCE_DESK,
    FINANCE_VIEWERS,
)
from core.constants.roles.roles import ACCOUNTANT, DIRECTOR, FINANCE, FINANCE_MANAGER, STATION_MANAGER
from core.permissions import RoleRequired

CanViewFinance = RoleRequired(FINANCE_VIEWERS)
CanRecordFinance = RoleRequired(FINANCE_DESK)
CanConfirmPayment = RoleRequired(FINANCE_DESK)
CanAuthorizeFinance = RoleRequired(FINANCE_AUTHORIZERS)
CanViewFinanceReports = RoleRequired(FINANCE_VIEWERS)

# The front desk raises invoices and takes money in (§2.E steps 3–4).
CanViewInvoices = RoleRequired(FINANCE_VIEWERS | CLIENT_DESK)
CanRecordInvoices = RoleRequired(CLIENT_DESK)
CanRecordPayment = RoleRequired(CLIENT_DESK)

# Refunds: Finance raises, Station Manager approves, Director authorizes,
# Accountant pays out (mirrors the requisition chain).
CanApproveRefund = RoleRequired(STATION_MANAGER, FINANCE_MANAGER)
CanAuthorizeRefund = RoleRequired(DIRECTOR)
CanProcessRefund = RoleRequired(ACCOUNTANT, FINANCE, FINANCE_MANAGER)

__all__ = [
    "CanApproveRefund",
    "CanAuthorizeFinance",
    "CanAuthorizeRefund",
    "CanConfirmPayment",
    "CanProcessRefund",
    "CanRecordFinance",
    "CanRecordInvoices",
    "CanRecordPayment",
    "CanViewFinance",
    "CanViewFinanceReports",
    "CanViewInvoices",
]
