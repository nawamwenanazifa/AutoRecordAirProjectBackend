"""The station's chart of accounts, for the general ledger, trial balance and
balance sheet. Fixed in code: revenue and expense accounts follow the
categories used on invoices and expenses."""
from django.db import models

from finance.constants import ExpenseCategory, RevenueCategory


class AccountType(models.TextChoices):
    ASSET = "asset", "Assets"
    LIABILITY = "liability", "Liabilities"
    EQUITY = "equity", "Equity"
    INCOME = "income", "Income"
    EXPENSE = "expense", "Expenses"


CASH, BANK, MOBILE_MONEY, PETTY_CASH = "1000", "1010", "1020", "1030"
RECEIVABLES = "1100"
PAYABLES, REFUNDS_PAYABLE = "2000", "2010"
CAPITAL, RETAINED_EARNINGS = "3000", "3100"
REFUNDS = "4900"
PETTY_CASH_EXPENSES = "5800"

REVENUE_ACCOUNTS = {category: str(4000 + 10 * i) for i, category in enumerate(RevenueCategory.values)}
EXPENSE_ACCOUNTS = {category: str(5000 + 10 * i) for i, category in enumerate(ExpenseCategory.values)}

_A, _L, _Q, _I, _E = AccountType.values

# code -> (name, type)
ACCOUNTS = {
    CASH: ("Cash on hand", _A),
    BANK: ("Bank", _A),
    MOBILE_MONEY: ("Mobile money", _A),
    PETTY_CASH: ("Petty cash", _A),
    RECEIVABLES: ("Owed by clients (receivables)", _A),
    "1200": ("Prepayments and other money owed to the station", _A),
    "1500": ("Equipment and other fixed assets", _A),
    "1590": ("Accumulated depreciation", _A),
    PAYABLES: ("Owed to suppliers and staff (payables)", _L),
    REFUNDS_PAYABLE: ("Refunds owed to clients", _L),
    "2100": ("PAYE owed", _L),
    "2110": ("NSSF owed", _L),
    "2200": ("Loans", _L),
    "2900": ("Other liabilities", _L),
    CAPITAL: ("Owner's capital", _Q),
    RETAINED_EARNINGS: ("Profit kept from earlier years", _Q),
    "3200": ("Owner's drawings", _Q),
    **{code: (f"{RevenueCategory(c).label} income", _I) for c, code in REVENUE_ACCOUNTS.items()},
    REFUNDS: ("Refunds to clients", _I),
    "4950": ("Other income", _I),
    **{code: (ExpenseCategory(c).label, _E) for c, code in EXPENSE_ACCOUNTS.items()},
    PETTY_CASH_EXPENSES: ("Petty cash expenses", _E),
    "5900": ("Depreciation", _E),
    "5910": ("Bank charges", _E),
    "5920": ("Loan interest", _E),
    "5930": ("Employer NSSF", _E),
}

ACCOUNT_CHOICES = [(code, f"{code} {name}") for code, (name, _) in sorted(ACCOUNTS.items())]

# These normally have a credit balance.
CREDIT_TYPES = frozenset({AccountType.LIABILITY, AccountType.EQUITY, AccountType.INCOME})
YEARLY_TYPES = frozenset({AccountType.INCOME, AccountType.EXPENSE})
