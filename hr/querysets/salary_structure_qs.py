"""
hr/querysets/salary_structure_qs.py
===================================

Query helpers for SalaryStructure.
"""
from django.utils import timezone

from core.models import SoftDeleteQuerySet


class SalaryStructureQuerySet(SoftDeleteQuerySet):

    # --- By user ------------------------------------------------------------

    def for_user(self, user_id):
        return self.filter(user_id=user_id)

    # --- By status ----------------------------------------------------------

    def active(self):
        return self.filter(is_active=True)

    def superseded(self):
        return self.filter(is_active=False)

    # --- Effective dating ---------------------------------------------------

    def effective_on(self, day):
        """Structures in effect on a given date.

        A structure is in effect on `day` if effective_from <= day and
        it is either still active or was the active one at that time.
        The service layer decides which is truly current; this queryset
        gives the candidates.
        """
        return self.filter(effective_from__lte=day)

    def current_for_user(self, user_id):
        """The single active structure for a user, or None."""
        return self.for_user(user_id).active().first()