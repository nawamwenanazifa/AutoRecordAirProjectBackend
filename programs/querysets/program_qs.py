"""programs/querysets/program_qs.py — query helpers for Program."""
from django.db.models import Q

from core.constants.choices import ApprovalStatus
from core.models import SoftDeleteQuerySet


class ProgramQuerySet(SoftDeleteQuerySet):

    def pending(self):
        return self.filter(approval_status=ApprovalStatus.PENDING)

    def approved(self):
        return self.filter(approval_status=ApprovalStatus.APPROVED)

    def rejected(self):
        return self.filter(approval_status=ApprovalStatus.REJECTED)

    def for_category(self, category_id):
        return self.filter(category_id=category_id)

    def presented_by(self, user):
        """Programs the user presents or produces."""
        return self.filter(
            Q(presenter=user) | Q(producer=user)
            | Q(pk__in=user.program_assignments.filter(is_deleted=False).values("program"))
        )

    def search(self, term):
        if not term:
            return self
        return self.filter(
            Q(name__icontains=term)
            | Q(description__icontains=term)
            | Q(category__name__icontains=term)
        )