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
from core.permissions import Capability

# Each class is one capability (core/access/capabilities.py): the defaults
# below are the RBAC table, and Settings can change them per role or user.
CanViewFinance = Capability("finance.view")
CanRecordFinance = Capability("finance.record")
CanConfirmPayment = Capability("finance.confirm_payment")
CanAuthorizeFinance = Capability("finance.authorize")
CanViewFinanceReports = Capability("finance.view_reports")
CanViewInvoices = Capability("finance.view_invoices")
CanRecordInvoices = Capability("finance.issue_invoice")
CanRecordPayment = Capability("finance.record_payment")
CanApproveRefund = Capability("finance.approve_refund")
CanAuthorizeRefund = Capability("finance.authorize_refund")
CanProcessRefund = Capability("finance.process_refund")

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
