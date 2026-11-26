"""programs/managers/airtime_slot_manager.py"""
from core.models import ActiveManager, AllObjectsManager
from programs.querysets.airtime_slot_qs import AirtimeSlotQuerySet


class ActiveAirtimeSlotManager(ActiveManager.from_queryset(AirtimeSlotQuerySet)):
    """Default manager — hides soft-deleted rows."""


class AllAirtimeSlotManager(AllObjectsManager.from_queryset(AirtimeSlotQuerySet)):
    """Unfiltered manager — admin/audit only."""