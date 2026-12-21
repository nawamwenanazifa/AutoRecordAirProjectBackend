"""
finance/exceptions.py
=====================

Module-specific exceptions. Each inherits from FinanceException (the
domain base) plus the matching HTTP class from core.exceptions.
"""
from core.exceptions import (
    BusinessRuleViolation,
    ConflictError,
    FinanceException,
    NotFound,
)


# --- Not found (404) --------------------------------------------------------

class InvoiceNotFound(FinanceException, NotFound):
    message = "No invoice found with the given ID."
    code = "FINANCE_INVOICE_NOT_FOUND"


class PaymentNotFound(FinanceException, NotFound):
    message = "No payment found with the given ID."
    code = "FINANCE_PAYMENT_NOT_FOUND"


class ExpenseNotFound(FinanceException, NotFound):
    message = "No expense found with the given ID."
    code = "FINANCE_EXPENSE_NOT_FOUND"


class BudgetNotFound(FinanceException, NotFound):
    message = "No budget found with the given ID."
    code = "FINANCE_BUDGET_NOT_FOUND"


# --- Business rules (422) ---------------------------------------------------

class InvoiceAlreadyPaid(FinanceException, BusinessRuleViolation):
    message = "This invoice is already fully paid."
    code = "FINANCE_INVOICE_ALREADY_PAID"


class InvoiceCancelled(FinanceException, BusinessRuleViolation):
    message = "This invoice has been cancelled and cannot be modified."
    code = "FINANCE_INVOICE_CANCELLED"


class PaymentExceedsInvoice(FinanceException, BusinessRuleViolation):
    message = "Payment exceeds the outstanding balance on the invoice."
    code = "FINANCE_PAYMENT_EXCEEDS_INVOICE"


class PaymentAlreadyConfirmed(FinanceException, ConflictError):
    message = "This payment has already been confirmed."
    code = "FINANCE_PAYMENT_ALREADY_CONFIRMED"


class CannotConfirmOwnPayment(FinanceException, BusinessRuleViolation):
    """A recorder cannot confirm their own payment — segregation of duties."""
    message = "You cannot confirm a payment you recorded yourself."
    code = "FINANCE_CANNOT_CONFIRM_OWN_PAYMENT"


class CannotConfirmPaymentOnOwnInvoice(FinanceException, BusinessRuleViolation):
    """Whoever issued the invoice cannot confirm money paid against it."""
    message = (
        "You issued this invoice, so another accountant or the finance manager "
        "must confirm payments against it."
    )
    code = "FINANCE_CANNOT_CONFIRM_OWN_INVOICE"


class BudgetAlreadyClosed(FinanceException, BusinessRuleViolation):
    message = "This budget is closed and cannot be modified."
    code = "FINANCE_BUDGET_ALREADY_CLOSED"


class BudgetExceeded(FinanceException, BusinessRuleViolation):
    message = "This amount exceeds the remaining budget for the department."
    code = "BUDGET_EXCEEDED"


class InvalidBudgetPeriod(FinanceException, BusinessRuleViolation):
    message = "Budget period end must be on or after start."
    code = "FINANCE_BUDGET_PERIOD_INVALID"


# --- Conflicts (409) --------------------------------------------------------

class InvoiceAlreadyInStatus(FinanceException, ConflictError):
    message = "This invoice is already in that status."
    code = "FINANCE_INVOICE_ALREADY_IN_STATUS"


__all__ = [
    "BudgetAlreadyClosed",
    "BudgetExceeded",
    "BudgetNotFound",
    "CannotConfirmOwnPayment",
    "CannotConfirmPaymentOnOwnInvoice",
    "CashHandoverNotFound",
    "CashHandoverRefused",
    "ExpenseNotFound",
    "InvalidBudgetPeriod",
    "InvoiceAlreadyInStatus",
    "InvoiceAlreadyPaid",
    "InvoiceCancelled",
    "InvoiceNotFound",
    "PaymentAlreadyConfirmed",
    "PaymentExceedsInvoice",
    "PaymentNotFound",
]

# --- Cash handover ------------------------------------------------------------

class CashHandoverRefused(FinanceException, BusinessRuleViolation):
    message = "This cash handover cannot be recorded."
    code = "FINANCE_CASH_HANDOVER_REFUSED"


class CashHandoverNotFound(FinanceException, NotFound):
    message = "No cash handover found with the given ID."
    code = "FINANCE_CASH_HANDOVER_NOT_FOUND"
