"""clients/querysets/client_qs.py"""
from django.db.models import Q

from clients.constants import ClientStatus
from core.models import SoftDeleteQuerySet


class ClientQuerySet(SoftDeleteQuerySet):
    def by_status(self, status):
        return self.filter(status=status)

    def active_clients(self):
        return self.by_status(ClientStatus.ACTIVE)

    def suspended(self):
        return self.by_status(ClientStatus.SUSPENDED)

    def blacklisted(self):
        return self.by_status(ClientStatus.BLACKLISTED)

    def search(self, term):
        if not term:
            return self
        return self.filter(
            Q(company_name__icontains=term)
            | Q(first_name__icontains=term)
            | Q(last_name__icontains=term)
            | Q(client_code__icontains=term)
            | Q(phone_number__icontains=term)
            | Q(email__icontains=term)
        )