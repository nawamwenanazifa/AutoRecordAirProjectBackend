"""
requisitions/querysets/requisition_qs.py
========================================

Query helpers for Requisition.

Organised by the three questions the module actually asks:

    * By who?     — requester, department
    * By state?   — status, open, terminal
    * By queue?   — awaiting finance / SM / director / accountant

The "queue" methods power the approval dashboards — each approver's
list view filters to the requisitions awaiting them.
"""
from django.db.models import Q

from core.models import SoftDeleteQuerySet
from requisitions.constants import RequisitionStatus


class RequisitionQuerySet(SoftDeleteQuerySet):

    # -------------------------------------------------------------------------
    # BY WHO
    # -------------------------------------------------------------------------

    def by_requester(self, user_id):
        """Requisitions created by a specific user."""
        return self.filter(requester_id=user_id)

    def for_department(self, department_id):
        """Requisitions attached to a specific department."""
        return self.filter(department_id=department_id)

    # -------------------------------------------------------------------------
    # BY STATE
    # -------------------------------------------------------------------------

    def by_status(self, status):
        return self.filter(status=status)

    def draft(self):
        return self.by_status(RequisitionStatus.DRAFT)

    def open_requisitions(self):
        """Anything not CLOSED.

        A declined requisition goes back to Finance (spec §3), so it is
        still in flight until Finance re-forwards or closes it."""
        return self.exclude(status=RequisitionStatus.CLOSED)

    # -------------------------------------------------------------------------
    # BY QUEUE — one per approval role
    # -------------------------------------------------------------------------

    def awaiting_finance(self):
        """Requisitions Finance needs to act on: newly submitted, or
        declined by the Station Manager or Director and returned."""
        return self.filter(status__in=[
            RequisitionStatus.SUBMITTED,
            RequisitionStatus.DECLINED_BY_STATION_MANAGER,
            RequisitionStatus.DECLINED_BY_DIRECTOR,
        ])

    def awaiting_station_manager(self):
        return self.by_status(RequisitionStatus.SENT_TO_STATION_MANAGER)

    def awaiting_director(self):
        return self.by_status(RequisitionStatus.SENT_TO_DIRECTOR)

    def awaiting_accountant(self):
        """Authorized requisitions ready for payment execution."""
        return self.by_status(RequisitionStatus.AUTHORIZED)

    def awaiting_closure(self):
        """Payment processed, awaiting final close by Finance."""
        return self.by_status(RequisitionStatus.PAYMENT_PROCESSED)

    # -------------------------------------------------------------------------
    # BY OUTCOME — for reports (§10)
    # -------------------------------------------------------------------------

    def authorized(self):
        """Requisitions that reached Director authorization — includes
        those subsequently paid and closed."""
        return self.filter(status__in=[
            RequisitionStatus.AUTHORIZED,
            RequisitionStatus.PAYMENT_PROCESSED,
            RequisitionStatus.CLOSED,
        ])

    def declined(self):
        """Requisitions refused at any level, including those Finance
        has since closed (read from the status history)."""
        return self.filter(status_history__new_status__in=[
            RequisitionStatus.DECLINED_BY_STATION_MANAGER,
            RequisitionStatus.DECLINED_BY_DIRECTOR,
        ]).distinct()

    def paid(self):
        """Requisitions where money has moved."""
        return self.filter(status__in=[
            RequisitionStatus.PAYMENT_PROCESSED,
            RequisitionStatus.CLOSED,
        ])

    # -------------------------------------------------------------------------
    # SEARCH
    # -------------------------------------------------------------------------

    def search(self, term):
        """Case-insensitive substring search over number, description,
        and justification. Empty term returns the queryset unchanged."""
        if not term:
            return self
        return self.filter(
            Q(requisition_number__icontains=term)
            | Q(description__icontains=term)
            | Q(justification__icontains=term)
        )