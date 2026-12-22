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
        """Requisitions Finance needs to act on: newly submitted, under
        review, approved by the Station Manager and to be sent to the
        Director, or declined and returned."""
        return self.filter(status__in=[
            RequisitionStatus.SUBMITTED,
            RequisitionStatus.UNDER_FINANCE_REVIEW,
            RequisitionStatus.APPROVED_BY_STATION_MANAGER,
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

    # Only an authorized requisition can be paid, and Finance also closes
    # declined ones, so CLOSED on its own says nothing about the outcome.

    def authorized(self):
        """Authorized by the Director, whether or not paid yet."""
        return self.filter(Q(status=RequisitionStatus.AUTHORIZED) | Q(payment_processed_at__isnull=False))

    def declined(self):
        """Refused and returned to Finance, or closed after a refusal."""
        return self.filter(
            Q(status__in=[
                RequisitionStatus.DECLINED_BY_STATION_MANAGER,
                RequisitionStatus.DECLINED_BY_DIRECTOR,
            ])
            | Q(status=RequisitionStatus.CLOSED, payment_processed_at__isnull=True)
        )

    def paid(self):
        """Requisitions where money has moved."""
        return self.filter(payment_processed_at__isnull=False)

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