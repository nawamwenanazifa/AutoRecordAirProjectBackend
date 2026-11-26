"""
requisitions/managers/requisition_manager.py
============================================

Active and All-Objects managers for Requisition.

The Active manager hides soft-deleted rows — that's what every
business query uses. The All-Objects manager exposes everything for
admin views, restore operations, and audit reports.

Both chain from RequisitionQuerySet, so every custom method on the
queryset (`.awaiting_finance()`, `.paid()`, etc.) is available
directly on `Requisition.objects`.
"""
from core.models import ActiveManager, AllObjectsManager
from requisitions.querysets.requisition_qs import RequisitionQuerySet


class ActiveRequisitionManager(ActiveManager.from_queryset(RequisitionQuerySet)):
    """Default manager — hides soft-deleted rows."""


class AllRequisitionManager(AllObjectsManager.from_queryset(RequisitionQuerySet)):
    """Unfiltered manager — admin/audit only."""