"""
reports/selectors/accounting_selectors.py
=========================================

The books: general ledger, trial balance and balance sheet.

Nothing is posted by hand for the station's daily work. Every entry is worked
out from the records, so the books can never disagree with them:

    invoice issued            Dr receivables          Cr income
    payment confirmed         Dr cash/bank/mobile     Cr receivables
    refund authorised         Dr refunds              Cr refunds payable
    refund paid out           Dr refunds payable      Cr cash/bank/mobile
    requisition authorised    Dr expense              Cr payables
    requisition paid          Dr payables             Cr cash/bank/mobile
    other expense             Dr expense              Cr cash/bank/mobile
    petty cash given out      Dr petty cash           Cr cash
    petty cash spent          Dr petty cash expenses  Cr petty cash

plus the journal entries an authorizer has posted (opening balances, capital,
loans, equipment, depreciation).

Income counts when it is invoiced and expenses when they are authorised or
incurred. The income statement counts money received and paid out instead, so
its profit differs by what is still owed.
"""
from collections import defaultdict
from datetime import date
from decimal import Decimal

from core.constants.choices import PaymentMethod
from core.utils.money import BASE_CURRENCY
from finance.accounts import (
    ACCOUNTS,
    BANK,
    CASH,
    CREDIT_TYPES,
    EXPENSE_ACCOUNTS,
    MOBILE_MONEY,
    PAYABLES,
    PETTY_CASH,
    PETTY_CASH_EXPENSES,
    RECEIVABLES,
    REFUNDS,
    REFUNDS_PAYABLE,
    RETAINED_EARNINGS,
    REVENUE_ACCOUNTS,
    YEARLY_TYPES,
    AccountType,
)
from finance.constants import ExpenseCategory, InvoiceStatus
from finance.models import (
    Expense,
    Invoice,
    JournalLine,
    JournalStatus,
    Payment,
    PettyCashFund,
    PettyCashTransaction,
    Refund,
    RefundStatus,
)
from reports.selectors.ledger_selectors import _local_date
from requisitions.constants import RequisitionStatus
from requisitions.models import Requisition

ZERO = Decimal("0.00")
_MONEY_ACCOUNTS = {
    PaymentMethod.CASH: CASH, PaymentMethod.MOBILE_MONEY: MOBILE_MONEY,
    PaymentMethod.BANK_TRANSFER: BANK, PaymentMethod.CHEQUE: BANK,
}


def _money(value):
    return f"{value:.2f}"


def _paid_from(expense):
    # Expenses recorded before the method was asked for follow the cashbook.
    if expense.payment_method:
        return _MONEY_ACCOUNTS[expense.payment_method]
    return CASH if expense.category == ExpenseCategory.UTILITIES else BANK


def _entries():
    """Every entry as (date, reference, description, debit account, credit account, amount)."""
    for inv in (
        Invoice.objects.exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED]).select_related("client")
    ):
        yield (
            _local_date(inv.issued_at or inv.created_at), inv.reference_number, f"Invoice: {inv.client.display_name}",
            RECEIVABLES, REVENUE_ACCOUNTS[inv.category], inv.amount,
        )

    for p in Payment.objects.filter(confirmed_at__isnull=False).select_related("invoice__client"):
        yield (
            _local_date(p.received_at), p.receipt_number or p.invoice.reference_number,
            f"Payment: {p.invoice.client.display_name}", _MONEY_ACCOUNTS[p.method], RECEIVABLES, p.amount,
        )

    for r in (
        Refund.objects.filter(status__in=[RefundStatus.AUTHORIZED, RefundStatus.PROCESSED])
        .select_related("payment__invoice__client")
    ):
        # A refund keeps only its latest date, so one paid out is entered on
        # the day it was paid.
        day, ref = _local_date(r.updated_at), r.payment.invoice.reference_number
        what = f"Refund: {r.payment.invoice.client.display_name}"
        yield day, ref, what, REFUNDS, REFUNDS_PAYABLE, r.amount
        if r.status == RefundStatus.PROCESSED:
            yield day, ref, what, REFUNDS_PAYABLE, _MONEY_ACCOUNTS[r.payment.method], r.amount

    for e in Expense.objects.select_related("requisition"):
        account, what = EXPENSE_ACCOUNTS[e.category], f"{e.paid_to}: {e.description}"
        authorized = _local_date(e.requisition.director_decided_at) if e.requisition else None
        if authorized:
            yield authorized, e.requisition.requisition_number, what, account, PAYABLES, e.amount
            yield e.incurred_on, e.reference_number, what, PAYABLES, _paid_from(e), e.amount
        else:
            yield e.incurred_on, e.reference_number, what, account, _paid_from(e), e.amount

    for req in Requisition.objects.filter(status=RequisitionStatus.AUTHORIZED).select_related("requester"):
        payee = req.payee or req.requester.get_full_name() or req.requester.username
        yield (
            _local_date(req.director_decided_at or req.updated_at), req.requisition_number,
            f"{payee}: {req.description}", EXPENSE_ACCOUNTS[req.category], PAYABLES, req.amount_requested,
        )

    funds = PettyCashFund.objects.select_related("custodian")
    moved = defaultdict(lambda: ZERO)
    for t in PettyCashTransaction.objects.filter(fund__in=funds):
        if t.is_replenishment:
            moved[t.fund_id] += t.amount
            yield t.date, "Petty cash", t.description, PETTY_CASH, CASH, t.amount
        else:
            moved[t.fund_id] -= t.amount
            yield t.date, "Petty cash", t.description, PETTY_CASH_EXPENSES, PETTY_CASH, t.amount
    for fund in funds:
        opening = fund.balance - moved[fund.pk]
        if opening > 0:
            who = fund.custodian.get_full_name() or fund.custodian.username
            yield _local_date(fund.created_at), "Petty cash", f"Fund opened for {who}", PETTY_CASH, CASH, opening


def _postings(until):
    """(date, reference, description, account, debit, credit) up to ``until``."""
    rows = []
    for day, ref, what, debit, credit, amount in _entries():
        if day <= until:
            rows.append((day, ref, what[:200], debit, amount, ZERO))
            rows.append((day, ref, what[:200], credit, ZERO, amount))
    journal = JournalLine.objects.filter(
        entry__status=JournalStatus.POSTED, entry__is_deleted=False, entry__date__lte=until,
    ).select_related("entry")
    rows += [
        (line.entry.date, line.entry.reference_number, line.entry.description, line.account, line.debit, line.credit)
        for line in journal
    ]
    return rows


def _unconverted():
    """Records in another currency from before amounts were converted. They
    are counted as if they were shillings, so the reader has to know."""
    return sum(
        model.objects.exclude(currency=BASE_CURRENCY).count() for model in (Invoice, Payment, Expense, Requisition)
    )


def _header(**extra):
    return {"currency": BASE_CURRENCY, "unconverted_records": _unconverted(), **extra}


def _balances(as_of, year_start):
    """Net debit per account at ``as_of``. Income and expenses start again at
    ``year_start``; what came before is in the profit kept from earlier years."""
    net = defaultdict(lambda: ZERO)
    for day, _ref, _what, account, debit, credit in _postings(as_of):
        if ACCOUNTS[account][1] in YEARLY_TYPES and day < year_start:
            account = RETAINED_EARNINGS
        net[account] += debit - credit
    return {code: amount for code, amount in sorted(net.items()) if amount}


def trial_balance(*, as_of, year_start=None):
    year_start = year_start or date(as_of.year, 1, 1)
    rows = [
        {
            "code": code, "name": ACCOUNTS[code][0], "type": AccountType(ACCOUNTS[code][1]).label,
            "debit": _money(max(net, ZERO)), "credit": _money(max(-net, ZERO)),
        }
        for code, net in _balances(as_of, year_start).items()
    ]
    return _header(
        as_of=as_of, year_start=year_start, rows=rows,
        total_debit=_money(sum((Decimal(r["debit"]) for r in rows), ZERO)),
        total_credit=_money(sum((Decimal(r["credit"]) for r in rows), ZERO)),
    )


def balance_sheet(*, as_of, year_start=None):
    year_start = year_start or date(as_of.year, 1, 1)
    sections = {kind: [] for kind in (AccountType.ASSET, AccountType.LIABILITY, AccountType.EQUITY)}
    totals = dict.fromkeys(sections, ZERO)
    profit = ZERO
    for code, net in _balances(as_of, year_start).items():
        name, kind = ACCOUNTS[code]
        if kind in YEARLY_TYPES:
            profit -= net
            continue
        amount = -net if kind in CREDIT_TYPES else net
        sections[kind].append({"code": code, "name": name, "amount": _money(amount)})
        totals[kind] += amount
    sections[AccountType.EQUITY].append(
        {"code": "", "name": "Profit for this year" if profit >= 0 else "Loss for this year", "amount": _money(profit)}
    )
    totals[AccountType.EQUITY] += profit
    return _header(
        as_of=as_of, year_start=year_start,
        assets=sections[AccountType.ASSET], liabilities=sections[AccountType.LIABILITY],
        equity=sections[AccountType.EQUITY],
        total_assets=_money(totals[AccountType.ASSET]),
        total_liabilities=_money(totals[AccountType.LIABILITY]),
        total_equity=_money(totals[AccountType.EQUITY]),
        total_liabilities_and_equity=_money(totals[AccountType.LIABILITY] + totals[AccountType.EQUITY]),
        # Without them the sheet shows only what this system has recorded.
        has_opening_balances=JournalLine.objects.filter(
            entry__status=JournalStatus.POSTED, entry__is_deleted=False,
        ).exists(),
    )


def general_ledger(*, start, end, account=None):
    """Each account's entries between two dates, with a running balance. The
    balance is on the account's normal side: debit for assets and expenses,
    credit for the rest."""
    grouped = defaultdict(list)
    for row in _postings(end):
        if account in (None, row[3]):
            grouped[row[3]].append(row)
    accounts = []
    for code, rows in sorted(grouped.items()):
        name, kind = ACCOUNTS[code]
        sign = -1 if kind in CREDIT_TYPES else 1
        opening = sum((sign * (r[4] - r[5]) for r in rows if r[0] < start), ZERO)
        balance, lines, debits, credits = opening, [], ZERO, ZERO
        for day, ref, what, _code, debit, credit in sorted((r for r in rows if r[0] >= start), key=lambda r: r[0]):
            balance += sign * (debit - credit)
            debits += debit
            credits += credit
            lines.append({
                "date": day, "reference": ref, "description": what,
                "debit": _money(debit), "credit": _money(credit), "balance": _money(balance),
            })
        if lines or opening:
            accounts.append({
                "code": code, "name": name, "type": AccountType(kind).label,
                "opening_balance": _money(opening), "lines": lines,
                "total_debit": _money(debits), "total_credit": _money(credits), "closing_balance": _money(balance),
            })
    return _header(start=start, end=end, accounts=accounts)


__all__ = ["balance_sheet", "general_ledger", "trial_balance"]
