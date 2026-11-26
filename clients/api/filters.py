"""
clients/api/filters.py
======================

Querystring filters for the Client list endpoint.

Each filter maps to one URL parameter:
    ?status=active
    ?client_type=company
    ?search=tech

Multiple filters combine with AND. Search matches on any of several
text fields (see the queryset's `search()` method).
"""
from django_filters import rest_framework as filters

from clients.models import Client


class ClientFilterSet(filters.FilterSet):
    status = filters.CharFilter(
        field_name="status",
        help_text="active | suspended | blacklisted",
    )
    client_type = filters.CharFilter(
        field_name="client_type",
        help_text="company | individual",
    )
    search = filters.CharFilter(
        method="filter_search",
        help_text="Case-insensitive substring on name, code, email, or phone.",
    )

    class Meta:
        model = Client
        fields = ["status", "client_type", "search"]

    def filter_search(self, qs, name, value):
        return qs.search(value)
    