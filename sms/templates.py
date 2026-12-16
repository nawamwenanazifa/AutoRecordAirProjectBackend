"""The words of each client message. Kept short: one SMS is 160 characters."""
from django.conf import settings
from django.utils import timezone


def _station():
    return getattr(settings, "SMS_STATION_NAME", "") or getattr(settings, "STATION_NAME", "AutoRecords Air")


def _money(amount, currency):
    try:
        value = f"{float(amount):,.0f}"
    except (TypeError, ValueError):
        value = str(amount)
    return f"{currency} {value}"


def _when(dt):
    return timezone.localtime(dt).strftime("%d/%m/%Y %H:%M") if dt else ""


def payment_received(payment, balance):
    inv = payment.invoice
    text = (
        f"{_station()}: We have received {_money(payment.amount, payment.currency)} "
        f"({payment.get_method_display().lower()}) on {_when(payment.received_at)} "
        f"for invoice {inv.reference_number}. "
    )
    text += (f"Balance due: {_money(balance, inv.currency)}. " if balance > 0 else "Invoice fully paid. ")
    return text + "Thank you."


def payment_receipt(payment):
    inv = payment.invoice
    return (
        f"{_station()}: Receipt {payment.receipt_number} confirms your payment of "
        f"{_money(payment.amount, payment.currency)} for invoice {inv.reference_number}. "
        f"Balance due: {_money(max(inv.outstanding_balance, 0), inv.currency)}. Thank you."
    )


def invoice_issued(invoice):
    text = (
        f"{_station()}: Invoice {invoice.reference_number} for "
        f"{_money(invoice.amount, invoice.currency)} has been issued to you"
    )
    if invoice.due_at:
        text += f", due {invoice.due_at:%d/%m/%Y}"
    return text + ". Pay at our front desk. Thank you."


def invoice_reminder(invoice):
    text = (
        f"{_station()}: Reminder: invoice {invoice.reference_number} has "
        f"{_money(invoice.outstanding_balance, invoice.currency)} unpaid"
    )
    if invoice.due_at:
        text += f" (due {invoice.due_at:%d/%m/%Y})"
    return text + ". Please pay at our front desk. Thank you."
