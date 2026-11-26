"""finance/managers/invoice_manager.py"""
from core.models import ActiveManager, AllObjectsManager
from finance.querysets.invoice_qs import InvoiceQuerySet


class ActiveInvoiceManager(ActiveManager.from_queryset(InvoiceQuerySet)):
    pass


class AllInvoiceManager(AllObjectsManager.from_queryset(InvoiceQuerySet)):
    pass