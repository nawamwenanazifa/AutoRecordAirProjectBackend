"""Shared helpers for the cross-module tests in this folder."""
import itertools
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from accounts.models import Role, User

_seq = itertools.count(1)


def make_user(role_name=None, **extra):
    n = next(_seq)
    role = Role.objects.get(name=role_name) if role_name else None
    return User.objects.create_user(
        username=f"{role_name or 'norole'}{n}",
        email=f"{role_name or 'norole'}{n}@example.test",
        password="StrongPass!234",
        role=role,
        **extra,
    )


def make_program(approved=True):
    from core.constants.choices import ApprovalStatus
    from programs.models import Program, ProgramCategory

    cat, _ = ProgramCategory.objects.get_or_create(name="Adverts")
    return Program.objects.create(
        name=f"Program {next(_seq)}",
        category=cat,
        frequency="daily",
        amount=Decimal("100000.00"),
        duration_minutes=30,
        approval_status=ApprovalStatus.APPROVED if approved else ApprovalStatus.PENDING,
    )


def slot_window(days_ahead=3):
    start = (timezone.now() + timedelta(days=days_ahead)).replace(microsecond=0)
    return start, start + timedelta(minutes=30)


def make_invoice(client, *, amount="100000.00", program=None, days=(0, 30)):
    from finance.constants import InvoiceStatus
    from finance.models import Invoice

    today = timezone.localdate()
    return Invoice.objects.create(
        reference_number=f"INV-T-{next(_seq):06d}",
        client=client,
        amount=Decimal(amount),
        period_start=today + timedelta(days=days[0]),
        period_end=today + timedelta(days=days[1]),
        status=InvoiceStatus.ISSUED,
        program=program,
    )


def pay(invoice, amount, *, recorder, confirmer):
    from finance.services.payment_service import confirm_payment, record_payment

    p = record_payment(
        invoice_id=invoice.pk, amount=Decimal(amount), method="cash",
        received_at=timezone.now(), actor=recorder,
    )
    return confirm_payment(payment_id=p.pk, actor=confirmer)
