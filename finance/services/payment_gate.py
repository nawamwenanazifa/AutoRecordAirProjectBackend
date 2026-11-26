"""
finance/services/payment_gate.py
================================

The payment-confirmation checker.

Programs' airtime scheduling service (§2.E) refuses to schedule airtime
until Finance installs a checker at AppConfig.ready(). That checker is
``is_payment_confirmed``, defined here.

Definition of "payment confirmed"
---------------------------------
For a given client and a given scheduled date, there exists at least
one CONFIRMED payment (``Payment.confirmed_at IS NOT NULL``) whose
Invoice's service period covers that date. In short:

    "Has this client paid for airtime covering this period?"

The check is deliberately permissive on the amount — the invoice's own
amount validation and the payment-exceeds-invoice rule already prevent
overpayment. The gate's only job is to answer yes/no on
"payment confirmation exists for this period".

If a stricter rule is later needed (e.g. "confirmed total must fully
cover the invoice amount"), tighten it here — every scheduling call
in the system routes through this function.
"""
from __future__ import annotations

from django.db.models import Sum

from finance.models import Payment


def is_payment_confirmed(*, client, scheduled_start):
    """Return True if the client has a confirmed payment covering
    ``scheduled_start``.

    Parameters
    ----------
    client : clients.Client
    scheduled_start : datetime or date
        The airtime window start. Only the date portion is used.

    Returns
    -------
    bool
    """
    day = scheduled_start.date() if hasattr(scheduled_start, "date") else scheduled_start

    confirmed_total = (
        Payment.objects
        .filter(
            invoice__client=client,
            invoice__period_start__lte=day,
            invoice__period_end__gte=day,
            confirmed_at__isnull=False,
        )
        .aggregate(total=Sum("amount"))
        .get("total") or 0
    )

    return confirmed_total > 0


__all__ = ["is_payment_confirmed"]