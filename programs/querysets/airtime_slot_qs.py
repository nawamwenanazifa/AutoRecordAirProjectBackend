"""programs/querysets/airtime_slot_qs.py — query helpers for AirtimeSlot."""
from django.db.models import Q

from core.models import SoftDeleteQuerySet
from programs.constants import ClearanceStatus


class AirtimeSlotQuerySet(SoftDeleteQuerySet):

    def with_details(self):
        """Load everything the schedule screens show about a slot."""
        return self.select_related(
            "program__category", "program__producer", "client", "presenter",
            "booking", "enrollment__product", "created_by",
            "cleared_by", "completed_by",
        )

    def pending_clearance(self):
        return self.filter(clearance_status=ClearanceStatus.PENDING)

    def cleared(self):
        return self.filter(clearance_status=ClearanceStatus.CLEARED)

    def for_client(self, client_id):
        return self.filter(client_id=client_id)

    def for_presenter(self, user_id):
        return self.filter(presenter_id=user_id)

    def overlapping(self, start, end, *, presenter=None, exclude_pk=None):
        """Slots whose [scheduled_start, scheduled_end] intersects [start, end]."""
        qs = self.filter(scheduled_start__lt=end, scheduled_end__gt=start)
        if presenter is not None:
            qs = qs.filter(presenter=presenter)
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        return qs

    def in_range(self, start, end):
        return self.filter(scheduled_start__gte=start, scheduled_end__lte=end)