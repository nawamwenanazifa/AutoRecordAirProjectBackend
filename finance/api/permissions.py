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
from core.permissions import BaseAppPermission, Capability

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
CanRecordCashPayment = Capability("finance.record_cash_payment")
CanSendClientMessages = Capability("finance.send_client_messages")
CanCreatePurchaseOrder = Capability("finance.create_purchase_order")


class CanRecordAnyPayment(BaseAppPermission):
    """Either kind of payment right. Which methods the user may use is
    checked against the submitted method in the view
    (``assert_can_record_method``)."""

    def has_permission(self, request, view):
        from core.access import user_has_capability

        user = getattr(request, "user", None)
        if user is not None and (
            user_has_capability(user, "finance.record_payment")
            or user_has_capability(user, "finance.record_cash_payment")
        ):
            return True
        return self.deny(
            request, view, "Your access rights do not allow recording payments.",
            code="CAPABILITY_REQUIRED", extra={"required_capability": "finance.record_cash_payment"},
        )


def assert_can_record_method(user, method):
    """Cash needs ``finance.record_cash_payment`` (or the full right);
    every other method needs ``finance.record_payment``."""
    from core.access import user_has_capability
    from core.constants.choices import PaymentMethod

    if user_has_capability(user, "finance.record_payment"):
        return
    if method == PaymentMethod.CASH and user_has_capability(user, "finance.record_cash_payment"):
        return
    from core.exceptions import PermissionDenied

    raise PermissionDenied(
        message="The front desk takes cash only. Bank, mobile money and cheque "
                "payments are recorded by the accountant.",
        code="CASH_ONLY",
    )
CanApproveRefund = Capability("finance.approve_refund")
CanAuthorizeRefund = Capability("finance.authorize_refund")
CanProcessRefund = Capability("finance.process_refund")

__all__ = [
    "CanSendClientMessages",
    "CanApproveRefund",
    "CanAuthorizeFinance",
    "CanAuthorizeRefund",
    "CanConfirmPayment",
    "CanProcessRefund",
    "CanRecordFinance",
    "CanRecordInvoices",
    "CanCreatePurchaseOrder",
    "CanRecordAnyPayment",
    "CanRecordCashPayment",
    "CanRecordPayment",
    "assert_can_record_method",
    "CanViewFinance",
    "CanViewFinanceReports",
    "CanViewInvoices",
]
