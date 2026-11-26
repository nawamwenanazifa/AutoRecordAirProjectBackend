"""finance/managers/payment_manager.py"""
from core.models import ActiveManager, AllObjectsManager
from finance.querysets.payment_qs import PaymentQuerySet


class ActivePaymentManager(ActiveManager.from_queryset(PaymentQuerySet)):
    pass


class AllPaymentManager(AllObjectsManager.from_queryset(PaymentQuerySet)):
    pass